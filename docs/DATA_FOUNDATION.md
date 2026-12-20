# Data foundation and model feature contract

## Inputs and provenance

The `market-data` branch is the versioned fact source. Its archived deed records and official WFS changes have transaction semantics; developer resources are asking-price observations with catalog source dates. The original repository contains ten 2023–24 listing extracts, the processed listing sample, transport locations, shopping-centre polygons and the original notebooks. Their historical analysis and spatial feature definitions remain useful, while listed and realized sale prices require separate statistical populations.

Run the preparation from the repository root with a local checkout of `market-data` and the explicit observation date. The initial validation workflow pins data revision `399ae1ed70a42d4d851a9fcbce94971aee2c3bfe`, runs the complete preparation and executes the notebook on a hosted runner. Its compact output is committed to this development branch; generated datasets are available as a short-retention workflow artifact and remain reproducible from the pinned input:

```bash
python -m pip install -r ANALYTICS/requirements.txt
python -m ANALYTICS.prepare_data --data ../warsaw-market-data --out ../weekly-model-data --as-of 2026-12-20
```

The generated manifest records the data and code revisions, cutoff, source-layer hashes, evidence counts and each output file's SHA-256. The audit source-view setup is shared with the existing production coverage audit to keep price and address normalization consistent. A local checkout at a recorded data-branch revision can reproduce the corresponding data population. Generated files are kept outside the analysis code repository.

## Grains and outputs

| Output | Grain and role |
| --- | --- |
| `transactions.parquet` | One reconciled archival transaction/unit or identifiable new WFS record. Includes price, date, sale-term flags, resolved geometry, versions and original price where a WFS overlap exists. |
| `weekly_offers.parquet` | One identifiable unit candidate per complete Sunday-ending week. Retains the selected document resource ID, SHA-256, retrieval batch, observed price, dates, source age, identity quality, consistency flags and geographic features. |
| `weekly_coverage.parquet` | One complete calendar week. Counts latest source documents, unique identifiable candidates, unidentified rows, missing information and price conflicts. |
| `valuation_training.parquet` | One strict transaction candidate, explicit label and the shared valuation feature set. |
| `valuation_scoring.parquet` | One identifiable weekly offer candidate with shared valuation inputs, observed asking price and confidence flags for subsequent comparison. |
| `feature_contract.json` | Explicit allowlist of predictors, label, keys, forbidden price inputs, optional rich features and temporal limitations. |
| `manifest.json` | Verified population counts, scope, provenance, source hashes and output manifests. |

## Reconciliation and eligibility

The archive and WFS are matched by official transaction UUID and cadastral unit identifier. The latest WFS record supplies fields where explicit values exist; otherwise archival values are retained. The fact table preserves original archival prices for matched records and a revision flag. New WFS records enter the fact table only when their two official identifiers are available and no archive match exists.

The fact table retains ineligible rows for quality analysis. The basic cohort requires a valid Warsaw deed date, known primary/secondary market, and positive price and area. The inherited broad plausibility ranges are 10–500 m² and 500–100,000 PLN/m² for realized transactions, with share and deal-type restrictions. The broad cohort allows missing sale terms; the strict modeling cohort requires a reported full share and free-market transaction (archive code `1` or WFS `wolnyRynek`). These thresholds are initial screening rules to be tested against distributions and error sensitivity. They do not prove that every remaining transaction is fully comparable. Special transactions and unknown fields have explicit reasons. The stricter cohort is the initial valuation training population, with broad-cohort sensitivity analysis planned.

For developer prices, we reuse the audit's wide eligibility range of 10–500 m² and 2,000–100,000 PLN/m², with explicitly non-residential types and reported unavailable statuses excluded. Unknown property type and unknown availability remain visible quality flags. Unit identity uses a normalized developer/address/unit combination where feasible, and a source-scoped project/unit fallback. Records without an identifiable unit remain in coverage counts. Each weekly source uses the most recent observed date within the previous 14 days, including all distinct documents on that day. This accounts for a missing publication day while retaining a measurable source age. The latest effective price on or before that source date is selected per identified unit; a missing effective date remains eligible. The row selection is deterministic and conflicting simultaneous prices are flagged. The candidate panel describes observed cennik units, with availability unverified wherever status is missing.

## Geography and feature parity

The first shared valuation feature set includes market segment, area, district, measured coordinates, date and straight-line distances to the original transport and shopping-centre layers. The original notebook calculated Haversine distances to the nearest stop and to a mall polygon centroid. The new implementation uses the same spherical metric via a unit-sphere nearest-neighbor search and retains kilometers. We estimate the location behind the legacy `centreDistance` column from 2023 listing coordinates and distances, then check reconstruction error on the separate 2024 cohort. This provides a measured common reference without inventing a city-center coordinate as a historical fact. The transport snapshots' exact vintage is undocumented; they are static geographic descriptors, with a historical-vintage sensitivity check required for valuation validation.

District resolution is reused from the source coverage audit. If reported coordinates conflict with an address-derived district, geographic distance inputs are kept missing for that offer and the original coordinates and flag remain inspectable. GPS-missing records can still contribute district-level analysis and valuation strata. Building year, room count, floor, material, condition and distances to other amenities are valuable original research features. Current developer files lack reliable coverage of several such attributes. A separate rich-feature experiment and additional contemporaneous geospatial enrichment are part of Stage 2/3. The shared core model's score does not depend on unavailable columns or imputed physical attributes without evidence.

## Time and leakage

`deed_date` is the notarial event time. The archive export has a delayed publication process and lacks full historical availability timestamps; `registry_version`, where present, is separate from the event date. A historical valuation backtest using this archive must test conservative reporting-lag scenarios, disclose retrospective availability and avoid look-ahead. For price-list history, `snapshot_date`, declared price effective date, retrieval batch and report week remain separate. Reports only use source dates at or before the weekly cutoff. Future-dated price records are excluded from the comparable snapshot. Current model scoring can use estimated area from the two asking price fields, with the area-derived flag carried into uncertainty assessment.

The original model's target `SquareMeterPrice` appeared among predictors. New valuation training and scoring share an explicit allowlist; realized price per square meter is the training label, and quoted prices only serve as subsequent valuation-comparison inputs. Identity, source IDs, listing prices and candidate quality flags are excluded from valuation predictors. Weekly inference precedes price-comparison ranking. A separate repricing model can later use point-in-time quoted-price history as predictors with a future, censored observed-price outcome.

## Validation checks

The preparation verifies unique transaction and unit-week identities, non-expanding geographic joins, valid source ages, no future effective or snapshot dates, non-empty modeling populations, geographic feature coverage, strict/broad eligibility, and source reconciliation. The evidence notebook reads the same manifest and datasets, reproduces selected counts with SQL and examines the original analytical population. Each later experiment retains its cohort, split, predictors, model configuration, and results so the performance can be independently checked.
