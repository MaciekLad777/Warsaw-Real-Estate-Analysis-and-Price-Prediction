# Live Warsaw market data

This ingestion pipeline extends the original analysis with observed daily developer price-list snapshots and actual residential transactions. GitHub-hosted Actions runs at 07:23 UTC every day, with a second 16:23 UTC attempt for unfinished or unsuccessful source checks. Successful source checks are skipped on the same UTC date; source failures maintain independent health and retrieval checkpoints. Historical backfill commits chunks of up to 500 source resources, processing up to five chunks in each Actions run. The next run is queued automatically while eligible history remains.

## Data branch

The `market-data` branch is the durable data store. Its initial December 2026 catalog contains 122,489 candidate resources, including non-Warsaw datasets screened during parsing. The seed contains 6,445 sampled resources and 392,092 residential RCN transaction records.

- `asking/catalog.parquet`: government catalog metadata, including source dataset/resource IDs, dates, formats and source URLs.
- `asking/resources/*.parquet`: append-only attempts ledger, with resource ID, source date, SHA-256, parser status and row counts. Use the highest attempt for each resource ID.
- `asking/content/*.parquet`: normalized Warsaw price observations, stored once per source dataset and content hash. Join with the ledger on `dataset_id` and content `source_sha256` = ledger `sha256` to reconstruct daily snapshots. Source effective date (`valid_from`) may differ from publication date. Contact fields are excluded; the developer tax ID is represented by a SHA-256 key.
- `rcn/*.parquet`: official residential deed records, partitioned by Warsaw archive. Deduplicate across periods using transaction, property and unit identifiers. The RCN manifest identifies the source URL and checksum. The city may revise older records and publishes with delays. `rcn/wfs/changes.parquet` stores recent official WFS additions and revisions by transaction ID and cadastral unit ID. When combining WFS and ZIP observations, match these identifiers and use the latest WFS version for overlapping records, retaining ZIP-only records. `rcn/wfs/manifest.json` reports overlap, new identifiable records and the version cutoff. The daily update tries the municipal Warsaw WFS first and falls back to the official nationwide Geoportal WFS if the municipality is unreachable. The provider latest version is tracked separately from the stored version, since Geoportal can lag municipal publication. The historical ZIP check is opportunistic because the municipal web page may be unavailable from hosted runners.

The official sources are [dane.gov.pl](https://dane.gov.pl/) and the [Warsaw RCN archives](https://architektura.um.warszawa.pl/udostepniane-dane-rcn1). The daily job inspects recent catalog additions and the city's archive links. Failed downloads and parse errors are recorded and may retry up to three times. Coverage depends on source publication and successful parsing. Backfilled source dates come from catalog metadata, while the batch filename records retrieval time. Future-dated source records are retained for audit and excluded from the observed coverage window. External developer URLs may be mutable; repeated URLs and hashes are preserved so consumers can identify uncertain historical snapshots. A removed offer does not prove a sale; RCN deed dates do not represent daily reporting dates.

Run manually via Actions → Warsaw market data → Run workflow, with `daily` or `backfill`.

## Coverage and quality audit

After the historical queue is empty, the workflow runs `audit_market.py` and saves the measured coverage and quality results to `market-data/audit/`. The report distinguishes source resource completeness, stored document rows, reconstructed date observations, identifiable unit candidates, market comparison counts, and deed records. It records source freshness, invalid dates, quality exclusions, duplicate-content ratios, missing fields, district resolution, price consistency, and external URL mutability risk.

The [operational reliability decision record](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/OPERATIONAL_RELIABILITY.md) documents source-specific clocks, recovery, CI checks and public status. Live source and weekly analysis states are independently inspectable.
