# Documentation and research evidence

This is the navigation page for the Warsaw Real Estate Weekly Intelligence portfolio. The project is organized around dated experiments and inspectable decisions. [Interactive product demo](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/demo/2026-12-20/) · [Live weekly report](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/) · [Repository overview](../README.md).

## Suggested reading paths

| Reader | Start here | Continue with |
| --- | --- | --- |
| Buyer or potential client | [Portfolio case study](PORTFOLIO_CASE_STUDY.md) · [Product walkthrough](PRODUCT_UX.md) | [Interactive demo](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/demo/2026-12-20/) |
| Data analyst | [Data foundation](DATA_FOUNDATION.md) · [Price drivers](PRICE_DRIVERS_FINDINGS.md) | [Market index](MARKET_INDEX_FINDINGS.md), [local comparable validation](LOCAL_PEERS_FINDINGS.md) |
| Data scientist / ML reviewer | [Valuation model card](VALUATION_MODEL_CARD.md) · [Valuation monitoring](VALUATION_MONITORING_FINDINGS.md) | [Predictive model audit](PREDICTIVE_VALIDATION_FINDINGS.md), [ranking research](OPPORTUNITY_FINDINGS.md) |
| Engineering reviewer | [Architecture and service runbook](WEEKLY_SERVICE.md) · [Operational reliability](OPERATIONAL_RELIABILITY.md) | [Reproduction commands](../README.md#rebuild-the-frozen-demo-locally), [publication workflows](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions) |

## Complete experiment map

Protocols document initial evaluation choices; findings record observed results, limitations and release decisions. Follow-up audits explicitly reuse historical evidence where indicated. Compact CSV/JSON evidence is retained in Git and larger artifacts can be regenerated from the pinned source.

| Research stage | Protocol / methodology | Results and decision | Executed notebook | Evidence |
| --- | --- | --- | --- | --- |
| Data foundation | [Feature contract and reconciliation](DATA_FOUNDATION.md) | [Measured baseline](DATA_FOUNDATION.md) | [01 · Foundation](../NOTEBOOKS/01_Weekly_Data_Foundation.ipynb) | [Manifest](evidence/data_foundation_manifest.json), [feature contract](evidence/feature_contract.json) |
| Geographic and structural price drivers | [Protocol](PRICE_DRIVERS_METHODOLOGY.md) | [Correlations, hedonic contrasts, PCA, Lasso, XGBoost and SHAP](PRICE_DRIVERS_FINDINGS.md) | [02 · Price drivers](../NOTEBOOKS/02_Warsaw_Price_Drivers.ipynb) | [Tables and figures](evidence/price_drivers/) |
| Transaction-equivalent valuation | [Protocol](VALUATION_PROTOCOL.md) | [Model card](VALUATION_MODEL_CARD.md) | [03 · Valuation](../NOTEBOOKS/03_Valuation_Experiments.ipynb) | [Experiments and manifest](evidence/valuation/) |
| Asking and transaction indices | [Protocol](MARKET_INDEX_PROTOCOL.md) | [Method selection and support tests](MARKET_INDEX_FINDINGS.md) | [04 · Market index](../NOTEBOOKS/04_Market_Index.ipynb) | [Links, stress tests, NBP comparison](evidence/market_index/) |
| Recorded price reductions and short outlook | [Protocol](REPRICING_OUTLOOK_PROTOCOL.md) | [Initial evaluation and release gates](REPRICING_OUTLOOK_FINDINGS.md) | [05 · Repricing](../NOTEBOOKS/05_Price_Reduction.ipynb), [06 · Outlook](../NOTEBOOKS/06_Market_Outlook.ipynb) | [Repricing](evidence/repricing/), [outlook](evidence/outlook/) |
| Opportunity ranking | [Protocol](OPPORTUNITY_PROTOCOL.md) | [Valuation and ranking decisions](OPPORTUNITY_FINDINGS.md) | [07 · Opportunity screen](../NOTEBOOKS/07_Opportunity_Screen.ipynb) | [Candidate evidence](evidence/opportunities/) |
| Local comparable refinement | [Protocol](LOCAL_PEERS_PROTOCOL.md) | [Independent peer reference and agreement gate](LOCAL_PEERS_FINDINGS.md) | [08 · Local comparable validation](../NOTEBOOKS/08_Local_Comparable_Validation.ipynb) | [Reference and ranking evidence](evidence/local_peers/) |
| Valuation monitoring and refresh | [Protocol](VALUATION_MONITORING_PROTOCOL.md) | [Update cadence and champion–challenger gate](VALUATION_MONITORING_FINDINGS.md) | [09 · Model monitoring](../NOTEBOOKS/09_Valuation_Monitoring.ipynb) | [Replay and monitoring](evidence/valuation_monitoring/) |
| Predictive validation audit | [Protocol](PREDICTIVE_VALIDATION_PROTOCOL.md) | [Tie-neutral ranking, missing follow-up and calendar horizons](PREDICTIVE_VALIDATION_FINDINGS.md) | [10 · Predictive validation](../NOTEBOOKS/10_Predictive_Validation.ipynb) | [Corrected results](evidence/predictive_validation/) |
| Product presentation and deployment | [Buyer experience and acceptance](PRODUCT_UX.md) | [Product and commercial decisions](PORTFOLIO_CASE_STUDY.md#commercial-proposition) | [Live demonstration](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/demo/2026-12-20/) | [Verified screenshots](evidence/product_ux/) |
| Operational reliability | [Source outage and recovery policy](OPERATIONAL_RELIABILITY.md) | [Weekly service architecture and maintenance](WEEKLY_SERVICE.md) | [Published timeline](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/archive.html) | [GitHub Actions](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions) |

## Reproducibility and operations

- [Frozen 20 December 2026 source revision](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/tree/399ae1ed70a42d4d851a9fcbce94971aee2c3bfe) is the common foundation of the research experiments.
- [Research README reproduction steps](../README.md#rebuild-the-frozen-demo-locally) build an isolated report from the pinned source and the documented frozen models.
- [Weekly service runbook](WEEKLY_SERVICE.md) explains publication, model updates, backup behavior, and presentation revision provenance.
- [Ingestion runbook (main branch)](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/main/live_data/README.md) documents source collection and history.
- [Market-data branch](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/tree/market-data) stores the evolving source data.
- [Weekly-reports branch](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/tree/weekly-reports) stores published analysis vintages and later model diagnostics.
- [Current service status](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/service-status.json) distinguishes source health from the historical analysis cutoff.
- [Original planning record](WEEKLY_ROADMAP.md) preserves the initial analytical agenda and product thesis. Completed studies above are the implementation record.

Representative successful research and release runs are linked from each findings document and from the [case study](PORTFOLIO_CASE_STUDY.md#validation-and-delivery). Retention-limited workflow artifacts are reproducible using the versioned inputs and documented commands.

## Original 2023–24 project

- [Data preprocessing notebook](../NOTEBOOKS/Data_preprocessing.ipynb)
- [Feature analysis notebook](../NOTEBOOKS/Features_analysis.ipynb)
- [Historical prediction notebook](../NOTEBOOKS/Real_estate_price_prediction.ipynb)
- [Power BI report](../REPORT/Warsaw%20real%20estate%20report.pbix)
- [Original raw exports](../RAW_DATA/), [processed population](../PREPROCESSED_DATA/), [original model artifact](../MODEL/prediction_model.joblib).

The original study is preserved as the research foundation. Stage 1 documents the original target-price leakage and the new feature contract. Stage 3 supplies the current valuation performance evidence.
