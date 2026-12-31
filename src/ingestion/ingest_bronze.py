"""Bronze layer batch ingestion (local files + mock API) into ADLS Gen2."""

from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests
from azure.core.exceptions import ResourceNotFoundError
from azure.identity import DefaultAzureCredential
from azure.storage.filedatalake import DataLakeServiceClient, FileSystemClient
from tenacity import (
    RetryCallState,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
STORAGE_ACCOUNT = os.getenv("AZURE_STORAGE_ACCOUNT", "stwocharrison")
API_BASE_URL = os.getenv("FISH_API_URL", "http://localhost:8000")
BRONZE_CONTAINER = "bronze"
MANIFEST_PATH = "_state/file_manifest.json"
WATERMARK_PATH = "_state/reviews_watermark.json"

LOCAL_FILES: dict[str, Path] = {
    "sales": REPO_ROOT / "data" / "raw" / "fish_market_sales.csv",
    "stores": REPO_ROOT / "data" / "reference" / "stores.csv",
    "fish_catalogue": REPO_ROOT / "data" / "reference" / "fish_catalogue.json",
    "price_list": REPO_ROOT / "data" / "reference" / "price_list.json",
}

API_RETRIES = 0


def get_bronze_client() -> FileSystemClient:
    """Connect to the ADLS Gen2 bronze container using Entra ID (az login)."""
    account_url = f"https://{STORAGE_ACCOUNT}.dfs.core.windows.net"
    credential = DefaultAzureCredential()
    service_client = DataLakeServiceClient(
        account_url=account_url, credential=credential
    )
    return service_client.get_file_system_client(BRONZE_CONTAINER)


def sha256_bytes(data: bytes) -> str:
    """Return the SHA-256 hex digest (fingerprint) for raw bytes."""
    return hashlib.sha256(data).hexdigest()


def read_json_state(fs: FileSystemClient, path: str) -> dict:
    """Read a JSON state file from ADLS, or return an empty dict if missing."""
    try:
        raw = fs.get_file_client(path).download_file().readall()
        return json.loads(raw.decode("utf-8"))
    except ResourceNotFoundError:
        return {}


def write_json_state(fs: FileSystemClient, path: str, payload: dict) -> None:
    """Write a JSON file to ADLS (overwriting if it exists)."""
    data = json.dumps(payload, indent=2).encode("utf-8")
    fs.get_file_client(path).upload_data(data, overwrite=True)


def _log_retry(retry_state: RetryCallState) -> None:
    """Log every failed API attempt before waiting and retrying."""
    global API_RETRIES
    API_RETRIES += 1
    exc = retry_state.outcome.exception() if retry_state.outcome else None
    wait_sec = retry_state.next_action.sleep if retry_state.next_action else 0
    print(
        f"[RETRY #{retry_state.attempt_number}] API error ({exc}) "
        f"— backing off {wait_sec:.1f}s..."
    )


@retry(
    retry=retry_if_exception_type(requests.RequestException),
    wait=wait_exponential(multiplier=0.5, min=0.5, max=8),
    stop=stop_after_attempt(6),
    before_sleep=_log_retry,
    reraise=True,
)
def fetch_json(endpoint: str, params: dict | None = None) -> tuple[bytes, dict]:
    """GET an API endpoint with exponential backoff on HTTP/network errors."""
    url = f"{API_BASE_URL}{endpoint}"
    resp = requests.get(url, params=params, timeout=10)
    resp.raise_for_status()
    return resp.content, resp.json()


def count_local_records(path: Path) -> int:
    """Count rows in a CSV (excluding header) or items in a JSON list."""
    if path.suffix == ".csv":
        return max(0, len(path.read_text(encoding="utf-8").splitlines()) - 1)
    if path.suffix == ".json":
        parsed = json.loads(path.read_text(encoding="utf-8"))
        return len(parsed) if isinstance(parsed, list) else 1
    return 0


def ingest_local_files(
    fs: FileSystemClient, batch_id: str, ingest_date: str
) -> dict[str, dict]:
    """Upload untouched local files + sidecars, skipping seen checksums."""
    manifest = read_json_state(fs, MANIFEST_PATH)
    results: dict[str, dict] = {}

    for source, local_path in LOCAL_FILES.items():
        raw_bytes = local_path.read_bytes()
        checksum = sha256_bytes(raw_bytes)

        if manifest.get(source) == checksum:
            print(f"[SKIP] file/{source} ({local_path.name}) already ingested.")
            results[f"file:{source}"] = {"status": "skipped", "records": 0}
            continue

        base_dir = f"files/{source}/ingest_date={ingest_date}"
        data_path = f"{base_dir}/{local_path.name}"
        meta_path = f"{data_path}.metadata.json"

        fs.get_file_client(data_path).upload_data(raw_bytes, overwrite=True)

        records = count_local_records(local_path)
        metadata = {
            "source_file": local_path.name,
            "sha256_checksum": checksum,
            "ingested_at": datetime.now(timezone.utc).isoformat(),
            "batch_id": batch_id,
            "size_bytes": len(raw_bytes),
            "record_count": records,
        }
        write_json_state(fs, meta_path, metadata)

        manifest[source] = checksum
        print(f"[UPLOADED] file/{source} ({records} records) -> bronze/{data_path}")
        results[f"file:{source}"] = {"status": "uploaded", "records": records}

    write_json_state(fs, MANIFEST_PATH, manifest)
    return results


def ingest_api_snapshot(
    fs: FileSystemClient, endpoint: str, batch_id: str, ingest_date: str
) -> dict:
    """Pull a full snapshot endpoint (/fish or /prices) and overwrite daily partition."""
    name = endpoint.lstrip("/")
    raw_bytes, payload = fetch_json(endpoint)
    records = len(payload.get("data", []))

    base_dir = f"api/{name}/ingest_date={ingest_date}"
    data_path = f"{base_dir}/{name}.json"
    meta_path = f"{data_path}.metadata.json"

    fs.get_file_client(data_path).upload_data(raw_bytes, overwrite=True)
    metadata = {
        "source_endpoint": endpoint,
        "sha256_checksum": sha256_bytes(raw_bytes),
        "ingested_at": datetime.now(timezone.utc).isoformat(),
        "batch_id": batch_id,
        "record_count": records,
    }
    write_json_state(fs, meta_path, metadata)
    print(f"[UPLOADED] api/{name} ({records} records) -> bronze/{data_path}")
    return {"status": "uploaded", "records": records}


def ingest_reviews_incremental(
    fs: FileSystemClient, batch_id: str, ingest_date: str
) -> dict:
    """Paginate /reviews incrementally using a watermark stored in ADLS."""
    state = read_json_state(fs, WATERMARK_PATH)
    watermark = state.get("last_posted_at")

    all_reviews: list[dict] = []
    page = 1
    while page is not None:
        params: dict[str, str | int] = {"page": page, "page_size": 100}
        if watermark:
            params["since"] = watermark
        _, payload = fetch_json("/reviews", params=params)
        all_reviews.extend(payload.get("data", []))
        page = payload.get("next_page")

    if not all_reviews:
        print(f"[SKIP] api/reviews — 0 new reviews since {watermark}.")
        return {"status": "skipped", "records": 0, "watermark": watermark}

    jsonl_bytes = ("\n".join(json.dumps(r) for r in all_reviews) + "\n").encode("utf-8")
    base_dir = f"api/reviews/ingest_date={ingest_date}"
    data_path = f"{base_dir}/reviews_{batch_id}.jsonl"
    meta_path = f"{data_path}.metadata.json"

    fs.get_file_client(data_path).upload_data(jsonl_bytes, overwrite=True)

    new_watermark = max(r["posted_at"] for r in all_reviews)
    metadata = {
        "source_endpoint": "/reviews",
        "previous_watermark": watermark,
        "new_watermark": new_watermark,
        "sha256_checksum": sha256_bytes(jsonl_bytes),
        "ingested_at": datetime.now(timezone.utc).isoformat(),
        "batch_id": batch_id,
        "record_count": len(all_reviews),
    }
    write_json_state(fs, meta_path, metadata)

    # Update watermark ONLY after the data upload has succeeded
    write_json_state(
        fs,
        WATERMARK_PATH,
        {
            "last_posted_at": new_watermark,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "batch_id": batch_id,
        },
    )
    print(
        f"[UPLOADED] api/reviews ({len(all_reviews)} new records, "
        f"watermark -> {new_watermark}) -> bronze/{data_path}"
    )
    return {
        "status": "uploaded",
        "records": len(all_reviews),
        "watermark": new_watermark,
    }


def main() -> None:
    global API_RETRIES
    API_RETRIES = 0
    start = time.monotonic()

    batch_id = str(uuid.uuid4())
    ingest_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    print(f"=== Bronze Ingestion Started | batch_id={batch_id} ===")

    fs = get_bronze_client()
    sources = ingest_local_files(fs, batch_id, ingest_date)
    sources["api:fish"] = ingest_api_snapshot(fs, "/fish", batch_id, ingest_date)
    sources["api:prices"] = ingest_api_snapshot(fs, "/prices", batch_id, ingest_date)
    sources["api:reviews"] = ingest_reviews_incremental(fs, batch_id, ingest_date)

    report = {
        "batch_id": batch_id,
        "ingest_date": ingest_date,
        "duration_seconds": round(time.monotonic() - start, 2),
        "api_retries": API_RETRIES,
        "sources": sources,
    }
    report_path = f"_reports/run_{ingest_date}_{batch_id}.json"
    write_json_state(fs, report_path, report)

    print("\n=== RUN REPORT ===")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
