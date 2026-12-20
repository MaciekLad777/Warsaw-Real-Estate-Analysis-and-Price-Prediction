# Live Warsaw market data

This ingestion pipeline extends the original analysis with observed daily developer price-list snapshots and actual residential transactions. GitHub-hosted Actions runs at 07:23 UTC every day. Historical backfill commits chunks of up to 500 source resources, processing up to five chunks in each Actions run. The next run is queued automatically while eligible history remains.

## Data branch

The `market-data` branch is the durable data store. Its initial December 2026 catalog contains 122,489 candidate resources, including non-Warsaw datasets screened during parsing. The seed contains 6,445 sampled resources and 392,092 residential RCN transaction records.

- `asking/catalog.parquet`: government catalog metadata, including source dataset/resource IDs, dates, formats and source URLs.
- `asking/resources/*.parquet`: append-only attempts ledger, with resource ID, source date, SHA-256, parser status and row counts. Use the highest attempt for each resource ID.
- `asking/content/*.parquet`: normalized Warsaw price observations, stored once per source dataset and content hash. Join with the ledger on `dataset_id` and content `source_sha256` = ledger `sha256` to reconstruct daily snapshots. Source effective date (`valid_from`) may differ from publication date. Contact fields are excluded; the developer tax ID is represented by a SHA-256 key.
- `rcn/*.parquet`: official residential deed records, partitioned by Warsaw archive. Deduplicate across periods using transaction, property and unit identifiers. The RCN manifest identifies the source URL and checksum. The city may revise older records and publishes with delays.

The official sources are [dane.gov.pl](https://dane.gov.pl/) and the [Warsaw RCN archives](https://architektura.um.warszawa.pl/udostepniane-dane-rcn1). The daily job inspects recent catalog additions and the city's archive links. Failed downloads and parse errors are recorded and may retry up to three times. Coverage depends on source publication and successful parsing. Backfilled source dates come from catalog metadata, while the batch filename records retrieval time. External developer URLs may be mutable; repeated URLs and hashes are preserved so consumers can identify uncertain historical snapshots. A removed offer does not prove a sale; RCN deed dates do not represent daily reporting dates.

Run manually via Actions → Warsaw market data → Run workflow, with `daily` or `backfill`.
