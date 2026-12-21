# Warsaw Weekly Market Intelligence — live service

**Public report:** [Warsaw Market Intelligence](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/) · [Frozen interactive demo](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/demo/2026-12-20/) · [Publication archive](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/archive.html) · [Research index](README.md) · [Weekly publisher](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/workflows/weekly-publication.yml).

The original project's geographical analysis, Lasso, XGBoost and SHAP research is extended into a reproducible weekly housing-market intelligence service. Its intended customer is a buyer or individual investor comparing Warsaw developer apartments. The report helps them monitor observed price changes, understand market context and prioritize comparisons. The public website is a working portfolio demonstration; no subscription, availability guarantee or payment flow is implied.

## Product experience

The [buyer-facing design and acceptance record](PRODUCT_UX.md) describes the revised experience, value proposition and browser checks. A [frozen interactive demonstration](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/demo/2026-12-20/) makes the validated later comparison method inspectable separately from the original publication archive.

The report provides interactive weekly matched-unit, raw and hedonic asking-price indices; separately dated mature primary/secondary RCN deed indices; district coverage; observed price reductions; model-validation evidence; price drivers and source-health indicators. Search results distinguish the independent local-value shortlist, valuation watchlist, conservative valuation threshold and divergent local price context. Users can filter by district, price and area, compare up to three observations, inspect empirical ranges and source links, copy shareable searches and export all filtered records to CSV.

Every chart, number and candidate is derived from a reproducible dataset. The app preserves unverified availability, inferred area, source age and other limitations; it presents the absence of conservative candidates as a valid result. It estimates transaction-equivalent reference prices, not certified valuations. Forecast/repricing research outputs stay out of public customer probabilities; the app displays the neutral planning scenario and observed reprice measurements.

## Architecture and weekly schedule

| Component | Purpose | Location |
| --- | --- | --- |
| Daily ingestion | Official developer price lists, RCN archive/WFS, resumable ledger and independent source retry at 07:23 and 16:23 UTC | [main ingestion workflow](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/main/.github/workflows/warsaw-market.yml), `market-data` branch |
| Weekly orchestration | Monday 09:37 UTC (10:37 CET / 11:37 CEST), daily 18:47 UTC recovery/status check; Sunday cutoff in Europe/Warsaw | `main/.github/workflows/weekly-publication.yml` |
| Shared as-of foundation | Rebuild reconciled snapshots, transactions and six geographic distances | `ANALYTICS/prepare_data.py`, SQL and manifest |
| Market indices | Adjacent matched-unit links and mature monthly primary/secondary indices with support gates | `ANALYTICS/market_index.py` |
| Valuation | Frozen selected XGBoost geo and primary-market district Lasso fallback; empirical intervals | `MODEL/weekly_valuation/valuation_model.joblib`, `ANALYTICS/valuation_research.py` |
| Research forecasts | Frozen repricing research models, fixed 4/8-week forecasting recipes; prospective outcome record | `MODEL/weekly_repricing/repricing_model.joblib`, `ANALYTICS/repricing_model.py`, `ANALYTICS/market_outlook.py` |
| Opportunity search | Transaction reference, independent local comparison, observed price changes and source checks | [Opportunity screen](../ANALYTICS/opportunity_screen.py), [local peers](../ANALYTICS/local_peers.py), [search CLI](../ANALYTICS/find_opportunities.py) |
| Report generation | Data reconciliation, interactive price charts, source-linked buyer comparisons, CSV/JSON and research monitoring | [Weekly report](../ANALYTICS/weekly_report.py), [renderer](../ANALYTICS/report_presentation.py), [report assets](../REPORTS/) |
| Valuation monitoring and review | Weekly distribution and coverage signals, matured-deed performance, separate challenger gate and scheduled review | [Monitor](../ANALYTICS/valuation_monitor.py), [challenger](../ANALYTICS/valuation_challenger.py), [main review workflow](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/main/.github/workflows/valuation-challenger-review.yml) |
| Durable vintages | Each Sunday report, source/code/model hashes, historical monitoring predictions | `weekly-reports/site/weeks/` and `weekly-reports/monitoring/` |
| Static publication | Public report and archive, cloud infrastructure independent of buyer's device | GitHub Pages |

The weekly workflow checks out the latest source and analysis revisions into separate folders. Scheduled workflows execute on the repository default branch; the lean scheduler checks out the dedicated research branch instead of replacing the original repository architecture. See [GitHub scheduled events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) and [GitHub Pages workflow publication](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site). A manual run can select a Sunday using `as_of`. The first demonstration reports the 20 December 2026 source snapshot; future scheduled runs use the latest completed Sunday.

## Validation and release logic

- Rebuild the Stage 1 foundation using a pinned Git checkout revision at run time, with grain, date, and join assertions. The snapshot date is a source metadata date, not guaranteed historical publication time.
- Recompute the Stage 4 index and district support gates; use missing values when links fail and record low-overlap flags. Keep the prior published vintage intact, report revisions when reconstructed values differ. The longest contiguous mature transaction sequence requires at least 300 deeds in each market per month and a minimum 180-day delay. If a mature month is still inadequately supported, stop at the previous supported month and flag the gap.
- Score the Stage 3 frozen model once per observed candidate. Verify latest observation date, identity uniqueness, coverage counts, interval and quality logic. Record model fit/publication date, training cutoff and scoring age. The frozen model is rescored against new offers each week. Weekly updating and model retraining are separate; an aged model prompts a visible caution and may be revalidated and replaced as a distinct release. Never silently overwrite a frozen trained model or claim live measured error.
- Preserve the Stage 5 `research_only` decision. The weekly repricing model evaluates current eligible units and saves the predictions outside the site in the research-monitoring directory. When an earlier four-week prediction matures, compute an aggregate diagnostic on matching observed labels. Forecast research snapshots likewise preserve origin, horizon, recipe and experimental prediction. Once a four- or eight-week forecast matures, the scheduled pipeline compares it with the current-vintage index movement and records both forecast and flat-benchmark errors. These monitoring outputs are for research; their current forecast or probability values do not enter the published ranking. Releasing a predictive feature requires a fresh prospective validation and explicit release-decision update.
- Reproduce Stage 6 priority/watchlist criteria and the audited independent local comparison method. Keep the local-value shortlist and divergent local-price context separate. Expose both gaps, independent support, price-driver evidence and source URLs; availability remains unverified. [Local comparison validation](LOCAL_PEERS_FINDINGS.md).
- Run [valuation monitoring](VALUATION_MONITORING_FINDINGS.md) alongside weekly scoring. Review cadence and new mature evidence control challenger evaluation; a passing candidate requires a reviewed release. [Predictive monitoring](PREDICTIVE_VALIDATION_FINDINGS.md) uses exact-calendar mature origins, neutral treatment of tied scores and audited follow-up completeness, recovering missed origin evaluations when later data become available.
- A failed build never replaces the previously deployed report. A repeat run for the same Sunday preserves the original archived vintage and republishes the archive. A new complete vintage has HTML, chart images, aggregate data, comparison JSON, provenance and research monitoring records. The workflow retains generated analytical output as a 90-day Actions artifact; compact report vintages and the monitoring files persist on their dedicated branch. The archive index lists every published report.

## Repository and portfolio presentation

| Research stage | Evidence |
| --- | --- |
| 1 — shared model data | [Data foundation](DATA_FOUNDATION.md), [notebook](../NOTEBOOKS/01_Weekly_Data_Foundation.ipynb) |
| 2 — factors and geographical analysis | [Price drivers](PRICE_DRIVERS_FINDINGS.md), [notebook](../NOTEBOOKS/02_Warsaw_Price_Drivers.ipynb) |
| 3 — transaction-equivalent valuation | [Model card](VALUATION_MODEL_CARD.md), [notebook](../NOTEBOOKS/03_Valuation_Experiments.ipynb) |
| 4 — market indices | [Index methodology](MARKET_INDEX_FINDINGS.md), [notebook](../NOTEBOOKS/04_Market_Index.ipynb) |
| 5 — predictive research | [Repricing and outlook](REPRICING_OUTLOOK_FINDINGS.md), [repricing notebook](../NOTEBOOKS/05_Price_Reduction.ipynb), [outlook notebook](../NOTEBOOKS/06_Market_Outlook.ipynb) |
| 6 — opportunity screening | [Ranking validation](OPPORTUNITY_FINDINGS.md), [notebook](../NOTEBOOKS/07_Opportunity_Screen.ipynb) |
| 7 — weekly integration | [Public report](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/), this runbook, [integration code](../ANALYTICS/weekly_report.py) |
| 8 — local comparable audit | [Independent peer reference](LOCAL_PEERS_FINDINGS.md), [notebook](../NOTEBOOKS/08_Local_Comparable_Validation.ipynb) |
| 9 — model monitoring | [Refresh strategy and guardrails](VALUATION_MONITORING_FINDINGS.md), [notebook](../NOTEBOOKS/09_Valuation_Monitoring.ipynb) |
| 10 — predictive audit | [Corrected validation](PREDICTIVE_VALIDATION_FINDINGS.md), [notebook](../NOTEBOOKS/10_Predictive_Validation.ipynb) |
| Product release | [UX and browser acceptance](PRODUCT_UX.md), [portfolio case study](PORTFOLIO_CASE_STUDY.md) |

The service demonstrates data engineering, hedonic and tree models, time-aware validation, uncertainty quantification, consumer decision-support and automated publication. A practical commercial offering could be a free weekly market overview alongside buyer-specific district/budget watchlists or a paid comparison briefing. The value hypothesis is reduced monitoring time and better inspection prioritization. Evidence of willingness to pay would require user interviews, trial usage and outcome measurement; this demonstration includes no paid product or revenue claims.

## Reproduction and maintenance

With the repository checked out on `weekly-intelligence`, a local source checkout at `../market-data`, the compatible frozen model environment installed, and a separate archive path:

```bash
pip install -r ANALYTICS/requirements.txt -r ANALYTICS/requirements-valuation.txt
git -C ../market-data checkout --detach 399ae1ed70a42d4d851a9fcbce94971aee2c3bfe
python -m ANALYTICS.prepare_data --data ../market-data --out ../foundation --as-of 2026-12-20
python -m ANALYTICS.weekly_report --data ../foundation --archive ../report-history --work ../generated-weekly --source-dir ../market-data --as-of 2026-12-20
```

Serve the generated `site/` folder with a static HTTP server (`python -m http.server --directory ../report-history/site 8000`) so the comparison JSON can load. Never use a later-trained model when producing earlier vintages. For an automated failure, inspect workflow logs and data date/support assertions. The last successful report remains published and clearly dated. Correct any source or code error on the appropriate branch, then manually dispatch the missing Sunday. Check `weekly-reports` for preserved vintages before rerunning. New model releases require a registered training revision, temporal validation and calibration before updating the weekly scorer. Additional district or offer status sources can enter only after consistent linkage and coverage checks.

Presentation-only corrections can be rendered from an archived immutable report JSON using `python -m ANALYTICS.report_presentation --report-dir ../report-history/site/weeks/2026-12-20 --edition weekly`. The presentation revision records the analysis/code revisions and canonical text hashes alongside the assets. The frozen product demonstration is stored separately so the published week retains its analytical meaning.


## First analytical publication — 20 December 2026

The complete cloud run [50659245550](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50659245550) rebuilt the source foundation, ran the integrated model service, preserved the weekly archive, and deployed GitHub Pages successfully. It reports 15,233 observed units, 14,248 matched units, index 102.218, +0.039% weekly matched change, 12,983 geographic plus 1,437 district-only estimates (14,420 total), 73 below-point-estimate units and 2,093 peer comparisons. No conservative priority candidate was manufactured. The site provides 13 diversified watchlist comparisons and 20 diversified peer comparisons, with 15,194 research-only repricing probabilities retained outside the page. A responsive browser verification confirmed that the 800,000 PLN / 40–80 m² search returns 27 matching watchlist observations and seven diversified comparisons; the CSV exported successfully. The filter reset presentation fix was deployed by [run 50659909800](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50659909800), which verified idempotent rebuilding of the existing vintage without recomputing or overwriting its data. On repeated weekly runs the original report data stays unchanged.



Operational reliability and outage/recovery tests are documented in [OPERATIONAL_RELIABILITY.md](OPERATIONAL_RELIABILITY.md). The public report displays independent current source checks and the archived analytical cutoff.


The [valuation monitoring and refresh policy](VALUATION_MONITORING_FINDINGS.md) adds weekly input-distribution diagnostics and post-release mature deed performance with explicit pending status. Every new vintage records the active model hash, coverage flags and review decision. The model remains frozen until a separately reviewed challenger release.

The [additional predictive validation](PREDICTIVE_VALIDATION_FINDINGS.md) replaces order-dependent ranking metrics with tie-neutral estimates, records distinct source follow-up and recovers missed matured origins. New adaptive probability candidates and calendar-aligned market forecasts accumulate independent research evidence. Published reports expose only evaluation progress, not individual research predictions.

The [later product presentation release](PRODUCT_UX.md) uses a separate recalculation of the same frozen source revision for the demo. It incorporates independent local asking prices, 62 concordant units, seven diversified cases, and zero conservative inspection candidates. The original analytical publication retains its legacy peer definition and original JSON/CSV/chart data.
