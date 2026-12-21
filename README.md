# Warsaw Real Estate | Weekly Market Intelligence

**Geospatial analysis, statistical modeling, machine learning and an automated buyer-facing service for Warsaw apartments.**

[**Open the interactive buyer demo →**](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/demo/2026-12-20/) · [Latest weekly report](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/) · [Full case study](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/PORTFOLIO_CASE_STUDY.md) · [Research and documentation index](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/README.md)

[![Warsaw buyer intelligence dashboard — actual frozen product demonstration](https://raw.githubusercontent.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/weekly-intelligence/docs/evidence/product_ux/desktop-overview.png)](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/demo/2026-12-20/)

## What the product solves

Buying an apartment requires checking multiple developer price lists, comparing locations and understanding whether an asking price is plausible. This project combines the original geographic price-driver research with official transaction deeds and recurring developer offer observations in a source-linked weekly decision-support service.

The report helps a buyer follow local market movements, filter alternatives by budget, district and area, and compare asking prices with transaction-equivalent estimates, uncertainty ranges and independent local competitors.

## Measured outcomes

All figures are from the frozen 20 December 2026 source snapshot and its documented research splits.

| Evidence | Result |
| --- | --- |
| Data engineering | **500,729** identified unit-week observations; **393,393** reconciled deed/unit records |
| Geographic valuation | **9.51% MdAPE**, 2,209 PLN/m² MAE on **6,684** reserved primary-market deeds |
| Benchmark improvement | **42.7%** lower primary geographic MAE than the district/market/size median |
| Current valuation coverage | **14,420 of 15,233** observed developer candidates (94.7%) |
| Buyer comparison | **62** offers meet the independent local asking-price and model-point criteria, yielding **7** diversified review candidates |

MdAPE denotes median absolute percentage error. Current offer comparisons preserve availability flags and empirical valuation uncertainty; held-out error concerns realized deed prices.

## The analytical journey

Each stage exposes the analytical question, alternative methods, evaluation data, results and decision. The [full case study](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/PORTFOLIO_CASE_STUDY.md) follows the research from the original project to the deployed service.

| Stage | Key decision | Study and notebook |
| --- | --- | --- |
| Data foundation | Reconcile archive/WFS deeds and as-of unit-week records; exclude target-price leakage. | [Methodology](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/DATA_FOUNDATION.md) · [01](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/NOTEBOOKS/01_Weekly_Data_Foundation.ipynb) |
| Price drivers | Test hedonic controls, Lasso, PCA, XGBoost, SHAP and matched feature ablations; retain interpretable distance features. | [Study](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/PRICE_DRIVERS_FINDINGS.md) · [02](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/NOTEBOOKS/02_Warsaw_Price_Drivers.ipynb) |
| Valuation | Select time-adjusted geographic XGBoost and primary district Lasso fallback through chronological and geographic validation. | [Model card](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/VALUATION_MODEL_CARD.md) · [03](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/NOTEBOOKS/03_Valuation_Experiments.ipynb) |
| Market indices | Prefer matched-unit asking-price links after controlled composition-shift experiments; retain separate mature deed indices. | [Index research](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/MARKET_INDEX_FINDINGS.md) · [04](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/NOTEBOOKS/04_Market_Index.ipynb) |
| Predictive models | Compare empirical and ML price-cut estimates and market forecasts; retain research status after failed release gates. | [Initial validation](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/REPRICING_OUTLOOK_FINDINGS.md) · [05](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/NOTEBOOKS/05_Price_Reduction.ipynb) · [06](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/NOTEBOOKS/06_Market_Outlook.ipynb) |
| Ranking and local comparables | Evaluate five comparable references; require independent local asking-price and valuation agreement. | [Initial ranking](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/OPPORTUNITY_FINDINGS.md) · [Local comparables](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/LOCAL_PEERS_FINDINGS.md) · [07](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/NOTEBOOKS/07_Opportunity_Screen.ipynb) · [08](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/NOTEBOOKS/08_Local_Comparable_Validation.ipynb) |
| Valuation MLOps | Compare frozen, semiannual and quarterly training strategies; implement drift diagnostics and champion–challenger review. | [Monitoring](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/VALUATION_MONITORING_FINDINGS.md) · [09](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/NOTEBOOKS/09_Valuation_Monitoring.ipynb) |
| Predictive model audit | Correct boundary score ties, incomplete observation and overlapping forecasts; compare adaptive baselines. | [Audit](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/PREDICTIVE_VALIDATION_FINDINGS.md) · [10](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/NOTEBOOKS/10_Predictive_Validation.ipynb) |
| Live product | Automate daily collection, weekly publication, recovery and browser-validated buyer comparisons. | [Reliability](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/OPERATIONAL_RELIABILITY.md) · [Product design](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/PRODUCT_UX.md) |

## Business value in practice

Try the [PLN 800,000 budget, 40–80 m² search](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/demo/2026-12-20/?view=peer&budget=800000&min=40&max=80#opportunities). On the frozen real dataset it returns **27 matching observations and seven diversified comparison candidates**. The user can inspect comparable local prices, modeled values, historical intervals and price changes, compare up to three apartments, share their filters or export all matching records.

![Sample of the complete apartment comparison workflow](https://raw.githubusercontent.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/weekly-intelligence/docs/evidence/product_ux/desktop-comparison.png)

A potential commercial offering is a free weekly market briefing and a buyer-specific paid watchlist or recurring comparison briefing. The value hypothesis is reduced manual monitoring time and better inspection prioritization. The product demo supports the search and comparison workflow; subscription pricing and willingness-to-pay require customer trials. [Commercial proposition and pilot metrics](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/PORTFOLIO_CASE_STUDY.md#commercial-proposition).

## Architecture, reliability and reproducibility

> **Official offers + transaction registry → versioned data → weekly modeling foundation → market indices, valuation and ranking → interactive dated report.**
>
> Predictive and valuation monitoring accumulate research outcomes for reviewed model releases.

Daily collection and weekly publication run in GitHub Actions. Monday reports use the completed Sunday cutoff; independent source retry and publication recovery preserve valid observations and the last completed edition. The artifact records its source, code and model revisions. [Architecture diagram and runbook](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/WEEKLY_SERVICE.md) · [Research reproducibility instructions](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/tree/weekly-intelligence#rebuild-the-frozen-demo-locally)

| Repository location | Responsibility |
| --- | --- |
| **main** | This portfolio landing page, [live-data ingestion](live_data/README.md) and [cloud workflows](.github/workflows/) |
| [weekly-intelligence](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/tree/weekly-intelligence) | Modeling code, executed notebooks, validation, report assets, research evidence and frozen bundles |
| [market-data](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/tree/market-data) | Versioned source observations, quality audits and ingestion progress |
| [weekly-reports](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/tree/weekly-reports) | Dated analytical publications, product demonstration and monitoring history |

## Original Warsaw real estate analysis

The project originated with a 2023–24 asking-price analysis of spatial access, apartment characteristics and price drivers using descriptive analysis, PCA, Lasso, XGBoost and SHAP. The original research remains accessible.

- [Data preprocessing and geographic features](NOTEBOOKS/Data_preprocessing.ipynb)
- [Feature correlations and importance](NOTEBOOKS/Features_analysis.ipynb)
- [Historical prediction experiment](NOTEBOOKS/Real_estate_price_prediction.ipynb)
- [Original Power BI report](REPORT/Warsaw%20real%20estate%20report.pbix)
- [Historical data](RAW_DATA/), [processed data](PREPROCESSED_DATA/), [original model artifact](MODEL/prediction_model.joblib)

The historical prediction experiment included target-price leakage. The redesigned feature contract and the reserved Stage 3 deed evaluation provide the current valuation performance evidence.

## Evidence boundaries

Developer price lists describe asking prices and unverified availability. The frozen report has 99.1% inferred candidate areas, and mature registry coverage ends May 2026 under the documented delay/support policy. The model intervals reflect historical deed errors. Forecast probabilities remain research-only pending sufficient prospective evidence.

[Explore the entire analytical process and supporting evidence →](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/README.md)
