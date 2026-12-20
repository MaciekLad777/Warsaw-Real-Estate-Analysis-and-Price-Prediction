# Stage 2 — What drives Warsaw apartment prices?

**Completed evidence:** [research findings and decision record](PRICE_DRIVERS_FINDINGS.md) · [executed notebook](../NOTEBOOKS/02_Warsaw_Price_Drivers.ipynb) · [evidence tables](evidence/price_drivers/).

## Research scope

This research stage asks which price differences are associated with apartment size, market segment, geography and infrastructure, and whether the original richer listing attributes improve explanatory prediction. We retain the original investigation of distance features, correlations, Lasso, PCA and SHAP. The purpose is to inform feature selection and model design for Stage 3 while making the evidence inspectable.

The input is the frozen Stage 1 data foundation at data revision `399ae1ed70a42d4d851a9fcbce94971aee2c3bfe`, observation cutoff 20 December 2026. Prepared files are verified against the SHA-256 manifest. The distinct populations are actual residential deeds, weekly observations from developer asking-price lists, and the original 2023–24 listing extracts. The richer legacy observations represent quoted prices and have no verified primary/secondary-market classification or transaction outcomes. They remain a separate analytical cohort.

## Population and analysis protocol

| Study | Population and design | Reason for the choice |
| --- | --- | --- |
| RCN coverage and selection | All valid deed years, broad and strict eligibility, and geographic completeness by year. | The archive combines periods of very different registration and feature completeness. An unfiltered historical analysis would confound source changes with market changes. |
| Main RCN price drivers | Strict sale cohort with geographic features, 2023–2025. All 18 districts are represented. | From 2023 the strict cohort and coordinate fields are substantially more consistently populated; 2026 is incomplete because of reporting delays. The 2023–25 analysis is retrospective and mature relative to the data cutoff. |
| Conditional price drivers | Log realized price per m², log area, log(1+distance), market segment, district fixed effects and calendar-month fixed effects. Building-level cluster-robust standard errors. | Relative price differences are easier to compare across periods and segments; log distances allow nonlinear proximity effects and handle zero distances. District/month controls reduce location and market-time composition effects. Building clustering acknowledges correlated transactions. |
| RCN structural feature study | Additional reported rooms and floor on their eligible complete-case subset. Separate primary/secondary regressions for core contrasts. | More property detail is available in deeds than current asking prices. Compare associations and market differences while retaining input feasibility for the weekly product. Reported RCN room counts may differ from advertisement room definitions. |
| Out-of-time exploratory comparisons | Train on 2023, select Lasso regularization on 2024, refit on 2023–24, evaluate a frozen 2025 holdout. Fixed XGBoost settings. | Tests temporal transportability and avoids random mixing of years. Date-derived calendar variables are learned only in training. Exact historical publication availability cannot be reconstructed, so this is a retrospective chronological evaluation and not a simulated real-time backtest. |
| Held-away spatial experiment | Approximate 2-km city blocks; reserve a deterministic hash-selected fifth of blocks, exclude them from 2023 and 2024 fitting, and evaluate their 2025 transactions. | Documents sensitivity to missing local examples using identical held-away test records for the median baseline and geographic tree model. Separately report errors on previously unseen street/building keys. |
| Legacy enriched feature comparison | Original raw Warsaw asking-price extracts (2023–24). Keep the first eligible observed row per listing ID, reconstruct original transport distances and derive districts. Train through February 2024, validate March–April, test May–June. | Addresses repeated monthly listing IDs and makes the old room, floor, building age, material, condition and amenity analysis useful. Distinct listing IDs can still refer to the same underlying property. Assess rich versus core features on the same held-out asking-price observations. |
| Weekly developer context | Candidate counts and raw asking-price medians by district for the week ending 28 December 2025 and the latest weekly cutoff. | Establishes feature feasibility for the customer product. The cohorts differ in stock timing, market composition and availability information; these summaries cannot establish transaction discounts. |

## Why these methods

- **Robust distributions and subgroup counts.** Prices are skewed, with heterogeneous coverage across district, segment and size. Medians, quartiles and counts support transparent comparisons. Property-size bands show the difference between unit price and total purchase price.
- **Spearman correlation.** Rank correlation is an inspectable first pass for nonlinear monotonic associations and is less dependent on extreme values than Pearson. It still reflects geography and mix. It does not identify a causal premium.
- **Clustered log-linear hedonic regression.** Estimate specified contrasts in percent, with 95% cluster-robust confidence intervals. Compare the same unadjusted and adjusted contrasts so the reader can see how results shift after accounting for observed characteristics and location/time controls. The reported intervals address sampling variation under the regression assumptions, not omitted-variable bias.
- **VIF and PCA.** The original distance variables measure related aspects of urban accessibility. Examine train-period collinearity and standardized PCA loadings; compare retaining the raw distance block against compressing it to at least 90% training variance inside a Lasso pipeline. The out-of-time comparison determines whether the complexity is justified, while raw variables remain interpretable.
- **Lasso and a district-size median reference.** The median is a transparent baseline fitted on training-only district/market/size strata (minimum 10 observations with progressively broader fallback groups). Standardization and regularization occur inside the training pipeline; choose alpha from a predeclared validation grid of 0.0005, 0.001, 0.003 and 0.01. The dependent variable is log price per m²; predicted log prices are exponentiated and evaluated in PLN/m². Conditional log prediction may differ from the arithmetic mean.
- **XGBoost and matched feature ablations.** Compare district/time/area inputs, the distance block and then coordinates on identical chronological data. Weighted trees capture interaction and threshold patterns; fixed modest hyperparameters prevent this exploratory stage from becoming a full optimization exercise. Trees cannot freely extrapolate a rising price level beyond learned time values; compare signed error as well as MAE, RMSE, median absolute percentage error and R².
- **TreeSHAP.** Exact XGBoost contribution values are evaluated on a deterministic held-out sample of up to 2,500 observations and checked for additivity against log-price predictions. One-hot contributions are summed per original categorical feature before ranking mean absolute grouped contributions. SHAP describes the fitted prediction function, with correlated feature attribution dependent on the model, not an intervention effect.

## Matched error uncertainty

Following the initial exploratory comparison, we added a paired cluster bootstrap diagnostic for the pre-existing feature ablations. The held-out observations and fitted models are frozen; each replicate resamples building clusters and re-computes the observation-weighted difference in absolute error. We use 1,000 deterministic replicates and the central 95% interval. RCN uses the observed address/building key, while legacy asking-price data uses approximately building-level rounded coordinates as a cluster proxy. The intervals describe uncertainty of paired test errors given these fitted models and cluster definitions; they do not include every source of training or deployment uncertainty. They are a diagnostic and not a new test-set model-selection procedure.

## Integrity and interpretation

The label is `target_price_per_m2`. Neither realized price, quoted price, nor the legacy calculated `SquareMeterPrice` is an input feature. Train-period preprocessing is used for validation and refitted only on permitted train+validation observations for the final 2025 test. Price and error comparisons use matching cohorts and explicit grain. The current model-feature contract is frozen from Stage 1; stage-2 exploratory experiments add time, size and distance transformations or analyze richer source-specific attributes, and save the exact split configuration. Current developer files lack reliable room/floor/availability fields and infer many apartment areas from published prices. Rich legacy features will inform future feature acquisition and source-specific modeling.

The hedonic coefficients and SHAP values are associations under observed features. Infrastructure, neighborhood amenities, construction quality, buyer tastes, developer positioning and unmeasured property attributes overlap; location and district effects are not causal estimates. Spatial layers are the original repository snapshots with uncertain historical vintage. The historical RCN observation/publication delay is another limitation when interpreting any retrospective test as a future operational model. Stage 3 will evaluate calibrated intervals, reporting-lag scenarios, and validated operational features.

## Reproduction

```bash
python -m pip install -r ANALYTICS/requirements.txt -r ANALYTICS/requirements-research.txt
python -m ANALYTICS.price_drivers --data ../weekly-model-data --out ../price-drivers-results
# Also install nbformat, nbclient and ipykernel to execute the evidence notebook.
WEEKLY_MODEL_DATA=../weekly-model-data PRICE_DRIVERS_RESULTS=../price-drivers-results python -m ANALYTICS.execute_notebook NOTEBOOKS/02_Warsaw_Price_Drivers.ipynb
```

The analytical script records input hashes, source revisions, model results, dependency versions and compact evidence tables. The evidence notebook reproduces selected counts and displays inspected results. A GitHub-hosted research-validation workflow runs on the development branch, with a pinned data-foundation artifact and a reproducible build fallback. This stage compares exploratory estimators; production valuation training and uncertainty calibration remain the next stage.

## Technical references

- Scikit-learn, [data leakage and preprocessing pipelines](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage).
- XGBoost, [Booster prediction and SHAP feature contributions](https://xgboost.readthedocs.io/en/stable/python/python_api.html#xgboost.Booster.predict).
- Statsmodels, [cluster-robust covariance](https://www.statsmodels.org/stable/generated/statsmodels.stats.sandwich_covariance.cov_cluster.html).
