# Warsaw apartment valuation — model card and decision record

**Status:** frozen research release, 20 December 2026. **Intended use:** weekly transaction-equivalent reference values for Warsaw developer apartment offers, with an explicit range and evidence. The research also validates geographically located secondary-market deeds.

## Evidence and reproducibility

- [Predeclared protocol](VALUATION_PROTOCOL.md), [executed valuation notebook](../NOTEBOOKS/03_Valuation_Experiments.ipynb), [development results](evidence/valuation/development.csv), [holdout diagnostics](evidence/valuation/holdout_metrics.csv), [manifest](evidence/valuation/manifest.json).
- [Training code](../ANALYTICS/valuation_research.py), [model implementation](../ANALYTICS/valuation_model.py), [frozen model](../MODEL/weekly_valuation/valuation_model.joblib), [scoring entry point](../ANALYTICS/score_valuation.py), [workflow](../.github/workflows/valuation-research.yml).
- The first complete execution was [GitHub Actions run 50647013514](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50647013514). The final scoring eligibility and asking-price invariance checks passed in [GitHub Actions run 50647541778](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50647541778). The manifest identifies the exact execution revision and hashes. The workflow retains complete predictions and the weekly scoring file as an Actions artifact. The compact notebook and evidence are retained in Git.

## Model selection

The Stage 2 feature study suggested that six infrastructure distances add substantial predictive information, direct coordinate inclusion adds little, and conventional tree regressors struggle with changing market levels. Stage 3 retained the Lasso and XGBoost methods of the original project and added CatBoost as a meaningful categorical-model comparison. The target is log PLN/m², with exponentiation for customer-facing PLN/m². The time-level adjustment removes a composition-adjusted historical market level before fitting the residual geographic and area relationship, then adds a bounded extrapolation back at the latest valuation date. Models are trained exclusively on deed prices. The production fitting data contain 91,671 strict, geolocated primary and secondary deeds from January 2023 through May 2026.

The development experiment used 17,630 evaluation records across three 2024 origins, each with a conservative six-month availability cutoff. Mean MAE gives equal weight to origin/market cells. The candidate selection was frozen before the two January–May 2026 test windows.

| Recipe | Geographic MAE (PLN/m²) | District-only MAE (PLN/m²) |
| --- | ---: | ---: |
| Hierarchical district/market/size median | 3,531 | 3,531 |
| Direct Lasso | 2,793 | **2,907** |
| Direct XGBoost | 2,774 | 2,907 |
| XGBoost flat market level | 2,700 | 2,976 |
| XGBoost trend, depth 4 | 2,524 | 2,905 |
| XGBoost trend, depth 6 | **2,492** | 2,958 |
| Direct CatBoost | 2,818 | 2,997 |
| CatBoost trend, depth 5 | 2,549 | 2,914 |
| CatBoost trend, depth 7 | 2,524 | 2,920 |
| CatBoost trend with coordinates | 2,549 | — |
| Separate CatBoost trend fits | 2,560 | 2,909 |

**Geographic model: XGBoost depth 6 with trend adjustment.** Its 2,492 PLN/m² development MAE was the lowest; depth 4 was 1.3% higher, outside the predeclared 1% tie tolerance. Relative to direct XGBoost of depth 4, trend adjustment with depth 4 itself reduced MAE by 9.0%, isolating the contribution of the temporal design. Depth 6 uses 300 trees, learning rate 0.05, 0.85 row/column sampling, minimum child weight 5 and L2 regularization 3. Raw coordinates were omitted from the final fit because the matched CatBoost ablation showed negligible change. Shared primary/secondary fitting was retained because separate fits did not improve the corresponding joint CatBoost recipe.

**District-only model: direct Lasso.** Alpha 0.001 with standardized numerical features, one-hot district and market, calendar trend, seasonality and log area. It was within 1% of the lowest district-only development MAE. The simpler hedonic structure supports a useful primary-market fallback. Its secondary-market performance failed the holdout benchmark, so the scoring interface excludes district-only secondary valuations. That production eligibility decision was made after examining the holdout; a future revised secondary fallback requires a fresh prospective evaluation.

## Reserved 2026 evaluation

13,229 mature deeds, 6,684 primary and 6,545 secondary. The January origin trained on 59,757 deeds through June 2025; the April origin trained on 68,369 through September 2025. All recipe choice used the 2024 development windows. The measured errors are full out-of-time predictions under a retrospective reporting-delay scenario.

| Model and segment | MAE PLN/m² | Median APE | Bias PLN/m² | RMSE PLN/m² | R² | Total MAE PLN |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Geo, all | 2,297 | 10.02% | −263 | 3,325 | .501 | 133,684 |
| Geo, primary | 2,209 | 9.51% | −5 | 3,182 | .531 | 127,610 |
| Geo, secondary | 2,387 | 10.59% | −526 | 3,465 | .470 | 139,888 |
| District, primary | 2,513 | 9.54% | +103 | 3,932 | .283 | 151,969 |
| District, secondary (research only) | 3,685 | 17.43% | +2,198 | 4,868 | −.045 | 206,387 |

Primary geographic MAE falls by 42.7% relative to the district/market/size median (3,854 PLN/m²). A 1,000-replicate paired building-cluster bootstrap estimates a reduction of 1,644 PLN/m² with conditional 95% interval [1,361, 1,901]. Secondary geographic MAE falls by 19.3% relative to 2,958 PLN/m², with reduction interval [505, 641]. Primary district-only MAE falls by 34.8%. Secondary district-only MAE increases by 24.6%, with an interval of [630, 821] PLN/m² for the deterioration. The bootstrap represents sampling variation in matched held-out errors conditional on fitted models, with dependence approximated by building clusters.

The geographically blocked holdout is harder. On 2,166 geographically separated deeds, geo MAE was about 2,884 PLN/m² versus 3,344 for the median baseline; January and April fold MAEs were 2,987 and 2,734. The model also gave 2,267 PLN/m² MAE on 7,014 unfamiliar buildings, compared with 2,332 on familiar buildings. High-error districts deserve attention: Wola (3,981 PLN/m² MAE, 81.9% 90%-interval coverage), Śródmieście (3,751) and Żoliborz (3,519). These are warnings for use of individual valuations in heterogeneous districts. [Spatial results](evidence/valuation/spatial.csv), [paired bootstrap](evidence/valuation/paired_bootstrap.csv).

Strict versus broad training had negligible impact on the final 2024 development fold with 180-day delay (geographic MAE 2,759 in both scenarios). Keep the stricter documented free-market and full-share cohort. Changing the delay to 120 or 240 days gave geo MAEs of 2,658 and 2,279 respectively on this specific fold. The differing results reveal the sensitivity of the extrapolated trend to the market-level endpoint; one favorable fold is insufficient evidence to change the locked delay. [Sensitivity experiments](evidence/valuation/sensitivity.csv).

## Predictive intervals and deployment

Calibration uses absolute out-of-time log residuals from January–June 2025 with market-specific finite-sample quantiles. The 2026 holdout achieved the following empirical coverage:

| Model / market | 80% interval | 90% interval | Mean 90% full width PLN/m² |
| --- | ---: | ---: | ---: |
| Geo / primary | 90.7% | 94.8% | 12,912 |
| Geo / secondary | 88.5% | 94.3% | 11,908 |
| District / primary | 85.1% | 91.4% | 12,431 |
| District / secondary research | 79.8% | 90.2% | 17,114 |

The geographic intervals are conservative on average but wide. December production calibration includes all matured 2025 and January–May 2026 rolling-origin residuals, after the held-out results are recorded. For the primary geographic model the production 90% band is approximately 0.73–1.37 times the point estimate. It is an empirical reference interval; later market shifts and temporal dependence can change its real coverage. A market-specific range can still conceal local undercoverage.

The latest observed developer week contains 15,233 candidates. 12,983 (85.2%) receive a geographic valuation, 1,437 (9.4%) a district-only estimate, and 813 (5.3%) an explicit unavailable status. Overall coverage is 94.7%. The scoring interface accepts known Warsaw district, market and area between 15 and 250 m². Geo eligibility additionally requires usable coordinates and all six distances. Secondary market scoring requires geo eligibility. The interface preserves area-derived, explicit-apartment, price-conflict and freshness flags. It separately calculates the observed asking-price gap, model date, training cutoff, and point/interval values in PLN/m² and total PLN.

For example, one observed 94.6 m² apartment in Ochota is advertised at 29,460 PLN/m² (2.787m PLN). The model estimates 22,073 PLN/m² (2.088m PLN), a 33.5% asking premium, with an 90% range of 16,159–30,151 PLN/m². The price is inside that range and area is derived, so this is a candidate for comparison and verification. The exact TreeSHAP contributions explain the log-price estimate using location, size, market and calendar effects. The market time level is reported separately. Linear fallback explanations use exact additive coefficient contributions. The notebook and `explanations.csv` preserve the examples.

## Limitations and intended decisions

The actual registry publication timestamps are unavailable, so the 180-day cutoff approximates information availability retrospectively. December scoring extrapolates the market-level component from May 2026; no contemporaneous December deed-price labels exist in this extract. The archive is sparse from June onward. Thus the current offer valuations are model estimates, with no measured December error. Prospective locked weekly scoring and later matured-deed backtesting are necessary for stronger reliability claims. Latest infrastructure definitions may differ from historical conditions. Current developer feeds do not reliably provide floor, room count, construction age, condition or apartment status. Stage 2's legacy feature-rich ablation established the predictive cost of missing richer features. Inferred area may incorporate both advertised price fields as a ratio and should be confirmed before a high-value decision. Asking price itself is excluded from all estimator inputs. The result supports preliminary comparisons and prioritization, with explicit uncertainty and source flags. It cannot certify individual property value or availability.

## Run the frozen scorer

From the repository root, install the recorded dependency versions using the model manifest and the requirements files. Score a prepared weekly feature file:

```bash
python -m ANALYTICS.score_valuation --model MODEL/weekly_valuation/valuation_model.joblib --offers generated-data/valuation_scoring.parquet --out generated-research/valuation/latest_weekly_valuations.parquet
```

The model is frozen prior to later weekly product integration. Weekly scoring and retraining have separate schedules; a newer data revision can be scored with this bundle while its age is reported. Any retraining requires rolling validation and an updated model manifest.


The [valuation monitoring and refresh policy](VALUATION_MONITORING_FINDINGS.md) documents the scheduled weekly diagnostics, retrospective cadence comparison and release-review gate.
