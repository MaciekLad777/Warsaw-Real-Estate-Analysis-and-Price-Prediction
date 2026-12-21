# Warsaw Real Estate Analysis and Price Prediction

![Warsaw Real Estate](./warsaw.jpeg)

**This project explores key factors driving apartment prices in Warsaw. It analyzes location, infrastructure access, building materials, and other variables to build a reliable machine learning model for property price prediction.**

---


## Warsaw Weekly Market Intelligence

[Open the live weekly report](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/) · [Publication archive](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/archive.html) · [Service methodology and architecture](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/WEEKLY_SERVICE.md)

The original geographic price-driver project has evolved into an automatically updated buyer intelligence service. Daily ingestion runs in GitHub Actions; a Monday publication rebuilds the Sunday observation snapshot, computes indices, values developer offers, compares similar units and publishes a source-linked report. Interactive search and CSV output let a buyer filter by district, budget and apartment size.

The validated geographic valuation model achieves a 9.51% median absolute percentage error and 2,209 PLN/m² MAE on 6,684 held-out primary-market deeds. It improves MAE by 42.7% relative to the district/market/size median. The research retains estimates with uncertainty and withholds forecast probabilities that failed prospective release gates. Decision quality is documented at every stage.

| Research process | Evidence |
| --- | --- |
| Data foundation and source quality | [Stage 1](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/DATA_FOUNDATION.md) |
| Geographic price drivers, PCA, Lasso and SHAP | [Stage 2](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/PRICE_DRIVERS_FINDINGS.md) |
| Out-of-time valuation and uncertainty | [Stage 3](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/VALUATION_MODEL_CARD.md) |
| Matched asking-price and deed indices | [Stage 4](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/MARKET_INDEX_FINDINGS.md) |
| Repricing and forecast validation | [Stage 5](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/REPRICING_OUTLOOK_FINDINGS.md) |
| Candidate comparison and rank robustness | [Stage 6](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/OPPORTUNITY_FINDINGS.md) |
| Cloud publication, monitoring and commercial concept | [Stage 7](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/WEEKLY_SERVICE.md) |

The [research branch](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/tree/weekly-intelligence) preserves the executed notebooks and model artifacts. The [weekly workflow](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/workflows/weekly-publication.yml) publishes each new vintage to the dedicated archive. The original analysis artifacts remain below.

## Original Project Overview

The project consists of four main components:

1. **Power BI Report**
   - Provides a visual introduction to the dataset and key pricing factors.
   - Shows how different features impact apartment prices.
   - Highlights correlations and trends between variables.

2. **Data Preprocessing**
   - Cleans and prepares raw data for modeling.
   - Assigns apartments to districts based on GPS coordinates.
   - Calculates distances to schools, malls, hospitals, transit hubs, etc.
   - Examines data distributions and removes outliers.

3. **Feature Correlation and Importance**
   - Identifies the most influential features affecting price.
   - Applies Lasso regression for linear analysis.
   - Uses SHAP values with XGBoost to capture non-linear relationships.

4. **Price Prediction Model**
   - Applies PCA to reduce dimensionality of correlated features.
   - Combines a Keras preprocessing pipeline with an XGBoost regressor.
   - Optimizes model parameters with RandomizedSearchCV.

---

## Project Structure

- `Warsaw_real_estate_analysis.pbix`  
  Power BI dashboard exploring price trends and feature impact.

- `Data_preprocessing.ipynb`  
  Jupyter notebook for cleaning, outlier removal, and feature engineering.

- `Features_analysis.ipynb`  
  Feature importance analysis using Lasso regression and SHAP.

- `Real_estate_price_prediction.ipynb`  
  Final ML pipeline using XGBoost and Keras preprocessing.

- `prediction_model.joblib`  
  Trained XGBoost model (Joblib format) ready for prediction.

---

## Model Performance

The original exploratory model reported a low historical error; the rework identified target leakage in that experiment and replaced its production performance claim with the reserved chronological evaluation documented in the Stage 3 model card above.

---

## How to Use

1. **Power BI Dashboard**  
   Open `Warsaw_real_estate_analysis.pbix` to explore interactive visualizations and key insights.

2. **Jupyter Notebooks**  
   Walk through the preprocessing, feature analysis, and modeling steps in the provided notebooks.

3. **Making Predictions**  
   Load the trained model from `prediction_model.joblib` and use it to predict apartment prices using your own data.

---



## Live market data pipeline

The [live data pipeline](live_data/README.md) collects official developer price-list snapshots and Warsaw residential transactions using scheduled GitHub Actions. Its persistent [market-data branch](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/tree/market-data) records ingestion progress and source provenance.

## Weekly Intelligence development

The [implementation roadmap](docs/WEEKLY_ROADMAP.md) connects the original price-driver research, geographic feature engineering, explanatory models and valuation pipeline to a weekly market intelligence product. The [data foundation](docs/DATA_FOUNDATION.md) documents the shared modeling population, temporal policy, reconciliation, feature whitelist and validation evidence. New experiments are developed on this branch alongside the original notebooks and the independently maintained live data pipeline.

The [Stage 2 price-driver research](docs/PRICE_DRIVERS_FINDINGS.md) presents conditional price associations, geographical feature ablations, PCA, Lasso, XGBoost and SHAP evidence, supported by the [executed research notebook](NOTEBOOKS/02_Warsaw_Price_Drivers.ipynb).

The [Stage 3 valuation model](docs/VALUATION_MODEL_CARD.md) compares a hierarchical median, Lasso, XGBoost and CatBoost using rolling-origin validation and a conservative transaction-registration delay. The selected geographic model achieves a 9.5% median absolute percentage error and 2,209 PLN/m² MAE on 6,684 reserved primary-market deeds, a 42.7% MAE improvement over the benchmark. The [executed valuation notebook](NOTEBOOKS/03_Valuation_Experiments.ipynb) presents the experiments, interval coverage, spatial validation and individual explanations. The frozen model produces a point estimate and empirical valuation range for 94.7% of the 15,233 observed developer candidates on 20 December 2026. The model card documents the limitations, including reporting delay, missing apartment characteristics and wide uncertainty intervals.

The [Stage 4 market index research](docs/MARKET_INDEX_FINDINGS.md) compares raw median, stratified, hedonic and matched-unit prices with mix-shift experiments, developer-cluster intervals and an independent NBP BaRN comparison. Its selected weekly matched-unit index covers 66 chronological links, preventing major changes in the observed price-list stock from being interpreted as equivalent price changes. [Executed index notebook](NOTEBOOKS/04_Market_Index.ipynb) and [weekly data](docs/evidence/market_index/weekly_offer_index.csv) preserve the evidence, alongside separate mature-period primary and secondary transaction indices.

The [Stage 5 repricing and short-horizon outlook research](docs/REPRICING_OUTLOOK_FINDINGS.md) tests rare-event price reductions and 4/8-week matched-index forecasts with held-out chronological windows, probability calibration, cluster uncertainty, and simple benchmarks. The original model and exploratory CatBoost challenger are preserved; the release gates withheld model-derived probabilities and forecasts because improvements did not generalize consistently. The [repricing notebook](NOTEBOOKS/05_Price_Reduction.ipynb) and [outlook notebook](NOTEBOOKS/06_Market_Outlook.ipynb) expose both positive evidence and failed experiments as part of the portfolio.

The [Stage 6 opportunity screen](docs/OPPORTUNITY_FINDINGS.md) turns valuation and price-list history into transparent apartment comparison and inspection lists. It validates rank criteria through synthetic known-discount experiments and retrospective weekly rank stability, applies source and uncertainty gates, and separates the conservative list from the buyer watchlist and peer asking-price comparisons. [Executed notebook](NOTEBOOKS/07_Opportunity_Screen.ipynb) and [current watchlist](docs/evidence/opportunities/latest_watchlist.csv) expose the methodology and actual cases without implying realized savings.

**Local comparable refinement.** [Executed notebook](NOTEBOOKS/08_Local_Comparable_Validation.ipynb) and [methodology and validation](docs/LOCAL_PEERS_FINDINGS.md) compare five reference methods, combine independent local seller comparisons with the transaction-equivalent valuation, and expose the [diversified buyer shortlist](docs/evidence/local_peers/concordant_shortlist.csv) and divergent local price context separately. The weekly service uses the selected 2 km reference.

**Valuation MLOps.** [Monitoring and refresh strategy](docs/VALUATION_MONITORING_FINDINGS.md) and [executed replay notebook](NOTEBOOKS/09_Valuation_Monitoring.ipynb) compare frozen, semiannual and quarterly fits, distinguish weekly offer-input diagnostics from delayed deed error, and define a guarded champion–challenger review with immutable model releases.

**Predictive model audit.** [Executed validation notebook](NOTEBOOKS/10_Predictive_Validation.ipynb) and [decision record](docs/PREDICTIVE_VALIDATION_FINDINGS.md) correct score ties, assess missing outcomes and dependent forecast horizons, and compare recency-based probability and robust drift challengers. The automated service accumulates prospective evidence before a predictive feature can be released.

**Buyer-facing product.** [Open the interactive product demonstration](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/demo/2026-12-20/) and [review the design and browser validation](docs/PRODUCT_UX.md). The report supports budget/area/district search, three-property comparison, local and modeled price evidence, useful uncertainty ranges, shareable filters, CSV exports and interactive index charts.

