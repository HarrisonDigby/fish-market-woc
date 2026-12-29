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
