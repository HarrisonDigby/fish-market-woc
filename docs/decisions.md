# Decision Log

## 001 — Cloud platform selection: Microsoft Azure
- **Date:** 2026-12-29
- **Decision:** Build the Fish Market data platform on Microsoft Azure (ADLS Gen2, Azure Databricks, Terraform, Azure DevOps).
- **Why:** Building on existing Azure experience to specialise further in Azure data architecture.
- **Cost Control:** £30 monthly budget alert configured; using `woc-harrison` resource group for clean teardown.

## 002 — Project Layout & Secret Management
- **Date:** 2026-12-29
- **Decision:** Keep the starter repository `src/` layout for pipelines and scripts, with `docs/` for architecture/decisions and `tests/` for checks.
- **Secrets:** Local configuration via environment variables (`.env` gitignored, `.env.example` committed as a template). Cloud secrets will live in Azure Key Vault.

## 003 — Slowly Changing Dimension (SCD) Choices
- **Date:** 2026-12-30
- **Fish prices (`dim_fish`):** **SCD Type 2** (keep full history with `valid_from`, `valid_to`, and `is_current`). Needed so historical revenue matches the price valid on the order date.
- **Customer addresses (`dim_customer`):** **SCD Type 1** (overwrite with latest address) for simplicity, as historical delivery addresses are not required for the six business questions.

### Carp Price Change Example (6 July 2024) in `dim_fish`
| fish_key | fish_id | fish_name | price_gbp | valid_from | valid_to | is_current |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| F05_v1 | F05 | Carp | 35.00 | 2024-01-01 | 2024-07-05 | false |
| F05_v2 | F05 | Carp | 15.00 | 2024-07-06 | null | true |

## 004 — Bronze Layout, Ingestion Tooling & Watermark Strategy
- **Date:** 2026-12-31
- **Storage & Layout:** Land all raw data in ADLS Gen2 (`stwocharrison`, container `bronze`) using Hive-style date partitions:
  - Files: `bronze/files/<source>/ingest_date=YYYY-MM-DD/<filename>`
  - API: `bronze/api/<endpoint>/ingest_date=YYYY-MM-DD/<filename>`
  - Control state & run logs: `bronze/_state/` and `bronze/_reports/`
- **Tool Choice:** Python script (`requests`, `tenacity`, `azure-storage-file-datalake`) authenticating via Entra ID (`DefaultAzureCredential`, no stored account keys). Chosen over Azure Data Factory because the local mock API (`localhost:8000`) is unreachable from cloud-hosted ADF without a self-hosted integration runtime, while still landing directly in ADLS Gen2 for Databricks in Module 5.
- **Metadata & Idempotency:** Raw files are uploaded untouched alongside a `.metadata.json` sidecar (`source_file`, `sha256_checksum`, `ingested_at`, `batch_id`). Files are deduplicated via a SHA-256 manifest in `bronze/_state/file_manifest.json`; API snapshot endpoints (`/fish`, `/prices`) overwrite their daily partition.
- **Watermark Strategy:** The latest `posted_at` timestamp for `/reviews` is stored in `bronze/_state/reviews_watermark.json` and updated only after all pages are fetched and uploaded to ADLS, preventing data loss if a run fails mid-pagination.
