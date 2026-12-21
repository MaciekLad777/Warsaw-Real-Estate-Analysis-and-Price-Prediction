# Warsaw Real Estate Analysis and Price Prediction

![Warsaw Real Estate](./warsaw.jpeg)

**This project explores key factors driving apartment prices in Warsaw. It analyzes location, infrastructure access, building materials, and other variables to build a reliable machine learning model for property price prediction.**

---


## Warsaw Weekly Market Intelligence

[Open the live weekly report](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/) · [Try the interactive product demo](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/demo/2026-12-20/) · [Publication archive](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/archive.html) · [Service methodology and architecture](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/WEEKLY_SERVICE.md)

The original geographic price-driver project has evolved into an automatically updated buyer intelligence service. Daily ingestion runs in GitHub Actions; a Monday publication rebuilds the Sunday observation snapshot, computes indices, values developer offers, compares similar units and publishes a source-linked report. The buyer-facing report supports budget, district and area filters, three-apartment comparisons, empirical valuation ranges, shareable search links, CSV exports and interactive market charts. The frozen product demo includes a PLN 800,000 example search with 27 matching observations and seven diversified comparison candidates. [Product design and acceptance evidence](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/blob/weekly-intelligence/docs/PRODUCT_UX.md).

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

