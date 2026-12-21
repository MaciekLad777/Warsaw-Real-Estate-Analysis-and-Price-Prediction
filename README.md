# Warsaw Real Estate | Weekly Market Intelligence

An end-to-end real estate intelligence project combining geospatial analysis, statistical modeling, machine learning and automated weekly publication for Warsaw apartments.

[**Open the interactive buyer demo →**](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/demo/2026-12-20/) · [Latest weekly report](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/) · [Complete case study](docs/PORTFOLIO_CASE_STUDY.md) · [Research and documentation index](docs/README.md)

[![Warsaw buyer intelligence dashboard with real valuation evidence](docs/evidence/product_ux/desktop-overview.png)](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/demo/2026-12-20/)

## Project objective

Help a buyer or individual investor answer three practical questions: how Warsaw's developer market is moving, whether a particular asking price is plausible, and which alternatives deserve inspection or a price discussion.

The original 2023–24 project explored apartment characteristics, geographic distances, dimensionality reduction, Lasso, XGBoost and SHAP. The new service extends that research with historical and continuously collected developer offers, official transaction deeds, time-aware validation, price indices and a source-linked apartment finder. It runs in GitHub Actions and publishes dated editions independently of a local machine.

## Results worth inspecting

All figures below are tied to the frozen **20 December 2026** source snapshot and its documented research splits.

| Evidence | Measured result |
| --- | --- |
| Data foundation | **500,729** identified unit-week observations and **393,393** reconciled deed/unit records |
| Primary geographic valuation | **9.51% MdAPE**, 2,209 PLN/m² MAE on **6,684** reserved 2026 primary deeds; 42.7% lower MAE than the district/market/size median |
| Visible valuation coverage | **14,420 of 15,233** current developer candidates receive a point estimate and empirical range (94.7%) |
| Weekly market index | **14,248 matched units** from 237 developers; 66 historical weekly links evaluated |
| Local comparisons | **62** source-eligible units satisfy both the independent local asking-price and model-point criteria, yielding **7** diversified review candidates |
| Product demo | PLN 800,000 budget, 40–80 m² returns **27** matching observations and seven diversified comparison candidates |

MdAPE is the median absolute percentage error. The valuation result measures held-out deed-price error, while current offer comparisons are estimates with uncertainty and unverified availability.

## Research journey

Each stage has a documented question, alternative methods, empirical evidence, decision and reproducible artifact. The numbered notebooks contain executed calculations and visual results.

| Stage | Key decision | Study and notebook |
| --- | --- | --- |
| 1 · Data engineering | Reconcile archive/WFS deeds, reconstruct as-of unit-week records and preserve quality flags. Exclude target-price leakage from valuation features. | [Data foundation](docs/DATA_FOUNDATION.md) · [Notebook](NOTEBOOKS/01_Weekly_Data_Foundation.ipynb) |
| 2 · Price drivers | Compare correlations, hedonic regression, Lasso, PCA, XGBoost, SHAP and feature ablations. Keep interpretable raw distance features. | [Study](docs/PRICE_DRIVERS_FINDINGS.md) · [Notebook](NOTEBOOKS/02_Warsaw_Price_Drivers.ipynb) |
| 3 · Valuation | Evaluate median, Lasso, XGBoost and CatBoost using chronological and spatial holdouts. Select time-adjusted geographic XGBoost and primary district Lasso fallback. | [Model card](docs/VALUATION_MODEL_CARD.md) · [Notebook](NOTEBOOKS/03_Valuation_Experiments.ipynb) |
| 4 · Market indices | Prefer matched-unit weekly asking links after mix-shift experiments; retain separate mature primary/secondary hedonic deed indices. | [Index research](docs/MARKET_INDEX_FINDINGS.md) · [Notebook](NOTEBOOKS/04_Market_Index.ipynb) |
| 5 · Predictive research | Compare empirical, logistic and boosted price-cut models and six short-term forecasting recipes. Keep probabilities and forecasts in research until release gates pass. | [Initial experiments](docs/REPRICING_OUTLOOK_FINDINGS.md) · [Price reductions](NOTEBOOKS/05_Price_Reduction.ipynb) · [Outlook](NOTEBOOKS/06_Market_Outlook.ipynb) |
| 6 · Offer ranking | Combine transaction-equivalent estimates, uncertainty, source checks and observed price history. Validate synthetic rankings. | [Ranking research](docs/OPPORTUNITY_FINDINGS.md) · [Notebook](NOTEBOOKS/07_Opportunity_Screen.ipynb) |
| 7 · Weekly integration | Compose the indicative valuation, ranking and indices into a dated weekly service with independent cloud collection and recovery. | [Service runbook](docs/WEEKLY_SERVICE.md) · [Operational reliability](docs/OPERATIONAL_RELIABILITY.md) |
| Follow-up · Local comparables | Compare five reference methods. Adopt a 2 km, size-adjusted, independent-developer median and require model agreement for local value comparisons. | [Comparison research](docs/LOCAL_PEERS_FINDINGS.md) · [Notebook](NOTEBOOKS/08_Local_Comparable_Validation.ipynb) |
| Follow-up · Valuation MLOps | Compare frozen, semiannual and quarterly refit strategies, monitor input drift and later matured-deed error, and gate challenger release. | [Monitoring](docs/VALUATION_MONITORING_FINDINGS.md) · [Notebook](NOTEBOOKS/09_Valuation_Monitoring.ipynb) |
| Follow-up · Predictive validation | Correct score ties, incomplete observation and dependent forecast horizons. Compare adaptive developer priors and robust drift alternatives. | [Audit](docs/PREDICTIVE_VALIDATION_FINDINGS.md) · [Notebook](NOTEBOOKS/10_Predictive_Validation.ipynb) |
| Follow-up · Product design | Build an interactive weekly service, automated cloud collection/recovery and immutable publications. Validate buyer journeys and live deployment. | [Product design](docs/PRODUCT_UX.md) · [Operational reliability](docs/OPERATIONAL_RELIABILITY.md) · [Service runbook](docs/WEEKLY_SERVICE.md) |

## From analysis to a commercial use case

The buyer demo supports district, budget and size filters; local and transaction-based references; empirical valuation ranges; observed 4-week changes; comparison of three apartments; shareable searches and CSV export.

[![Budget-filtered apartment finder with transaction-equivalent and local price references](docs/evidence/product_ux/desktop-finder.png)](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/demo/2026-12-20/?view=peer&budget=800000&min=40&max=80#opportunities)

A recurring service could offer a free city-level market briefing and a subscription for buyer-specific watchlists, scheduled alerts and comparison briefings. The commercial hypothesis is reduced manual monitoring time and better inspection prioritization. The implemented demo shows the workflow; the [case study](docs/PORTFOLIO_CASE_STUDY.md#commercial-proposition) describes a future trial and success metrics.

## System and reproducibility

```mermaid
flowchart TD
    A["Official developer price lists"] --> D["Versioned market-data branch"]
    B["Warsaw transaction archive and WFS"] --> D
    C["Legacy geographic features"] --> F["As-of modeling foundation"]
    D --> F
    F --> I["Matched and hedonic indices"]
    F --> V["Frozen valuation and intervals"]
    F --> P["Predictive research"]
    V --> R["Independent local comparisons"]
    I --> S["Weekly report"]
    R --> S
    P --> M["Prospective monitoring"]
    V --> M
    S --> W["Immutable weekly-reports archive"]
    W --> G["Interactive GitHub Pages"]
    M --> W
```

Daily ingestion runs on hosted GitHub Actions; the report is generated weekly. The default-branch scheduler selects a Sunday cutoff and pinned source revision, then executes the research branch. Failed source checks are independently recorded and retried. Published vintages remain reproducible and dated. [System architecture and runbook](docs/WEEKLY_SERVICE.md) · [Operational evidence](docs/OPERATIONAL_RELIABILITY.md).

### Rebuild the frozen demo locally

Run with Python 3.11 in an isolated environment. The data branch contains the historical Parquet store and is larger than the code checkout.

```bash
git clone --branch weekly-intelligence https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction.git warsaw-research
git clone --branch market-data --single-branch https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction.git market-data
git -C market-data checkout --detach 399ae1ed70a42d4d851a9fcbce94971aee2c3bfe
cd warsaw-research
python -m pip install -r ANALYTICS/requirements.txt -r ANALYTICS/requirements-valuation.txt
python -m ANALYTICS.prepare_data --data ../market-data --out ../foundation --as-of 2026-12-20
python -m ANALYTICS.weekly_report --data ../foundation --archive ../report-preview --work ../generated-weekly --source-dir ../market-data --as-of 2026-12-20
python -m http.server --directory ../report-preview/site 8000
```

Open `http://localhost:8000`. The [data manifest](docs/evidence/data_foundation_manifest.json), [model manifest](docs/evidence/valuation/manifest.json) and [documentation index](docs/README.md#reproducibility-and-operations) record source and dependency details, validation workflows and individual experiment entry points. The `report-preview` folder is for an isolated local reproduction.

### Repository layout

| Location | Role |
| --- | --- |
| [ANALYTICS/](ANALYTICS/) | Reproducible preparation, experiments, scoring, monitoring and publication |
| [NOTEBOOKS/](NOTEBOOKS/) | Executed studies and original research notebooks |
| [docs/](docs/README.md) | Protocols, methodological decisions, model cards, validation tables and product evidence |
| [MODEL/](MODEL/) | Frozen research and validated valuation artifacts, with release manifests |
| [REPORTS/](REPORTS/) | Browser report template, interactive charts and rendering assets |
| [main branch](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/tree/main) | Project landing page, daily collection and scheduled publication workflows |
| [market-data branch](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/tree/market-data) | Versioned source observations, quality audits and ingestion state |
| [weekly-reports branch](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/tree/weekly-reports) | Dated analytical publications, product demo and research monitoring |

**Original project:** [Historical data preparation](NOTEBOOKS/Data_preprocessing.ipynb), [feature analysis](NOTEBOOKS/Features_analysis.ipynb), [original model experiment](NOTEBOOKS/Real_estate_price_prediction.ipynb) and [original Power BI report](REPORT/Warsaw%20real%20estate%20report.pbix). The original experiment is retained as a historical artifact; the current valuation claims refer to the independently validated Stage 3 release.

## Evidence boundaries

Registry data arrive with reporting delays; the 20 December mature transaction series ends May 2026. Developer price lists are observed asking prices and do not establish closed sales or availability. Approximately 99.1% of the latest candidate areas are inferred from reported price fields. Historical intervals and out-of-time error support comparison decisions, with delayed prospective validation underway. The predictive research remains gated: the historical price-cut and market-forecast candidates did not establish the necessary release evidence.

For further reading, start with the [case study](docs/PORTFOLIO_CASE_STUDY.md) or navigate directly to an experiment through the [documentation index](docs/README.md).
