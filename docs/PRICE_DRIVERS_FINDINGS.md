# Warsaw price drivers — findings and decisions

**Completed Stage 2 • 20 December 2026 data cutoff • [executed notebook](../NOTEBOOKS/02_Warsaw_Price_Drivers.ipynb) • [verified research run](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50642668817).**

This study extends the original feature-correlation, geographic distance, Lasso, PCA and SHAP work. It uses the official residential deed population for realized pricing and the original rich listing extracts for a separate asking-price feature experiment. The [research protocol](PRICE_DRIVERS_METHODOLOGY.md) defines the samples, transformation choices, comparison methods and limitations. All numerical tables can be inspected in [research evidence](evidence/price_drivers/).

## Population and source coverage

The main RCN study contains **78,442** strict-eligible, geo-complete 2023–2025 deeds across all 18 Warsaw districts: 35,978 primary and 42,464 secondary records. The years prior to 2023 exhibit large variations in documented sale terms or coordinate availability, notably sparse geographic information in 2017–2020 and low strict eligibility in 2021–2022. The 2026 deed year is incomplete at the source cutoff. The coverage chart identifies this source regime change before the regression work begins. Train, validation and retrospective test populations contain 22,997 (2023), 24,209 (2024) and 31,236 (2025) records respectively. [Coverage evidence](evidence/price_drivers/rcn_coverage_by_year.csv)

The original raw listing exports contain 54,315 Warsaw observations. Removing repeated listing IDs leaves 30,619 first eligible observations; 30,595 can be assigned a district. The 2024 May–June holdout contains 6,679 distinct listing IDs. The historical enriched asking-price population remains separate from the deed study, because the two sources measure different price outcomes and the older advertisement records can repeat the same property under different identifiers. [Legacy source evidence](evidence/price_drivers/summary.json)

## 1. Location and proximity matter, with different relationships by market

Spearman rank correlations with deed price per m² are approximately −0.50 for center distance, −0.48 for metro distance and −0.34 for tram distance. These raw relationships motivate, but cannot substitute for, the conditional study. [Correlation matrix](evidence/price_drivers/spearman_correlations.csv)

| Specified contrast | Raw difference | Adjusted difference | Adjusted 95% cluster-robust CI |
| --- | ---: | ---: | ---: |
| Area 40 → 60 m² | −3.68% | −2.22% | −2.67% to −1.76% |
| Metro 0.5 → 1.5 km | −12.00% | −2.28% | −3.46% to −1.09% |
| Center 3 → 6 km | −16.77% | −11.33% | −13.90% to −8.69% |
| Tram 0.2 → 0.8 km | −6.99% | +0.70% | −0.05% to +1.47% |
| Mall 0.5 → 2 km | −8.93% | −1.93% | −3.46% to −0.38% |
| Primary vs secondary | −11.20% | −5.64% | −7.03% to −4.23% |

The hedonic model uses log price per m², district and deed-month controls, size, market and the proximity block, with building-cluster robust standard errors across 14,617 clusters. It explains 48.5% of the in-sample log-price variation. The metro association falls substantially after conditioning on observed characteristics. The tram interval includes zero, so a separate tram premium is not supported by this specification. These are observational associations: omitted building quality, local demand, development composition and potentially undated infrastructure features prevent causal interpretations. [Hedonic estimates](evidence/price_drivers/hedonic_effects.csv)

Market segment matters. The adjusted metro contrast for primary deeds is −7.49% (95% CI −9.42% to −5.51%), while for secondary deeds it is +0.33% (−0.51% to +1.18%). This motivates segment-specific and interaction-based experiments. It also makes a single uniform metro adjustment inappropriate for the eventual valuation product. A conditional market indicator is not an estimate of a developer discount, particularly when building characteristics and delivery timing are unavailable.

The district choropleths in the notebook use an identical PLN/m² color scale for the two 2025 markets. For instance, median primary and secondary realized prices on Wola are approximately 24,769 and 17,992 PLN/m²; on Białołęka they are 12,722 and 13,714 PLN/m². Raw medians describe different mixes of completed transactions across districts. The size distributions also differ. This is a practical reason to calculate a quality-adjusted market index before interpreting raw monthly medians as appreciation. [District evidence](evidence/price_drivers/rcn_by_district_2025.csv)

![2025 realised price geography with a common color scale](evidence/price_drivers/figures/district_price_geography.png)

![Raw and adjusted hedonic contrasts](evidence/price_drivers/figures/conditional_price_contrasts.png)

## 2. The original spatial feature engineering has measured predictive value

The 2025 retrospective test uses 31,236 identical strict geographic deeds across all exploratory estimators. Model choices are assessed on the 2024 validation population, with 2023 as the initial fitting period and 2023–24 as the refit population. The 2025 test results are descriptive evidence for this research stage.

| Model | 2024 validation MAE | 2025 test MAE | 2025 median percentage error |
| --- | ---: | ---: | ---: |
| District-size median | 3,369 | 3,213 | 16.36% |
| Lasso district-time | 2,828 | 3,039 | 14.24% |
| Lasso + distances | 2,763 | 2,917 | 13.70% |
| Lasso + distance PCA | 2,775 | 2,937 | 13.67% |
| XGBoost district-time | 2,823 | 2,800 | 13.40% |
| XGBoost + distances | 2,648 | 2,502 | 11.99% |
| XGBoost + distances and coordinates | 2,626 | 2,497 | 12.06% |

MAE values are PLN/m². [Model comparison](evidence/price_drivers/rcn_model_comparison.csv)

Adding the original proximity block to the district-time XGBoost reduces test MAE by 298 PLN/m² (10.6%). The paired building-cluster bootstrap difference is −298 PLN/m², with a 95% interval of −404 to −190. This is direct out-of-time evidence that the spatial feature engineering contributes beyond district, size, market and time. The fully geographic model reduces the median-reference error by 716 PLN/m² (22.3%). Adding raw coordinates to the distance model changes MAE by only −5 PLN/m² with a bootstrap interval spanning zero (−38 to +27). Raw coordinates therefore remain a candidate for Stage 3 sensitivity analysis. [Paired error evidence](evidence/price_drivers/rcn_paired_mae_comparison.csv)

This evidence is stronger than treating a raw correlation or a feature-importance bar as predictive value. The latter describe the data or a fitted function, while a matched ablation measures improvement in a held-out population.

![Paired test MAE confidence intervals](evidence/price_drivers/figures/paired_mae_comparison.png)

## 3. PCA was tested and has limited value here

The maximum distance-block VIF is 2.50. Five of six standardized distance components are required to exceed 90% fit-period variance, with the first four explaining 89.5% and five explaining 95.6%. The PCA Lasso has 20 PLN/m² higher 2025 MAE than the raw-distance Lasso (bootstrap interval for the difference +1 to +41). The raw block retains directly meaningful variables and gives the better measured error in this experiment. [PCA variance and loadings](evidence/price_drivers/distance_pca_variance.csv), [paired MAE comparison](evidence/price_drivers/rcn_paired_mae_comparison.csv)

**Decision:** retain geographical distance features in their original interpretable representation for the next valuation experiment. This preserves the original project's principled use of PCA as an evaluated method and leaves an inspectable reason for the final feature representation.

## 4. Explainability and location generalization

Exact TreeSHAP for the predeclared fully geographic XGBoost was checked for additive reconstruction on 2,500 randomly selected 2025 deeds. The leading mean absolute grouped contributions are time index, metro distance, center distance, market segment and latitude. SHAP contributions are log-price units, with importance dependent on the fitted model and correlated features. They complement the regression and ablation results rather than imply an independent causal premium. [SHAP evidence](evidence/price_drivers/rcn_shap_importance.csv)

Spatial stress testing excludes a predetermined fifth of approximately 2-km city blocks from model fitting. On 5,924 2025 observations in 18 held-away blocks, the fully geographic model's MAE is 2,331 PLN/m² versus 2,471 for the district-size reference. Its R² on this subset is −0.125. On previously unseen address/building keys in the full 2025 test (17,523 observations), MAE is 2,669 PLN/m², higher than the overall 2,497. These results identify a local generalization problem that must be reflected in confidence estimates and location-subgroup checks. The overall 2025 fully geographic model also has signed bias near −1,184 PLN/m², highlighting the need for time-level recalibration when prices evolve. [Spatial stress](evidence/price_drivers/rcn_spatial_stress_test.csv), [subgroup evidence](evidence/price_drivers/rcn_test_subgroups.csv)

## 5. The rich property features in the original project add measurable value

Comparing the same 6,679 held-out legacy asking-price listing IDs:

| Legacy feature experiment | Core MAE (PLN/m²) | Rich MAE (PLN/m²) | Relative change |
| --- | ---: | ---: | ---: |
| Lasso | 2,407 | 2,004 | −16.7% |
| XGBoost | 1,975 | 1,666 | −15.6% |

The XGBoost rich-versus-core paired difference is −309 PLN/m², with a rounded-location cluster bootstrap interval of −343 to −275. Building age ranks third in the rich legacy TreeSHAP analysis, while building type, condition, nearby amenities, elevators and building material also contribute. On the separate matched RCN structural subset (76,271 records), including reported rooms and floor increases in-sample hedonic R² from 0.494 to 0.523. These two forms of evidence support the importance of property characteristics in the original research. The results are still asking-price and retrospective association experiments rather than proof of the same gain at present-day transaction valuation. [Legacy ablation](evidence/price_drivers/legacy_feature_ablation.csv), [legacy paired comparison](evidence/price_drivers/legacy_paired_mae_comparison.csv), [legacy SHAP](evidence/price_drivers/legacy_shap_importance.csv), [matched RCN fit](evidence/price_drivers/summary.json)

Current developer candidate observations lack reliable room/floor/status fields and frequently infer area from published prices. Building age, condition, building type and contemporaneous amenities are therefore concrete feature-enrichment priorities before a higher-detail customer valuation can be supported. The core geographic valuation path remains useful for today's data, with explicitly lower confidence where property characteristics or precise location are missing.

## Stage 3 decision record

1. Use a district/size baseline and hedonic linear model alongside XGBoost and CatBoost. Retain the original geographic proximity block and test interactions or segment-specific fits based on the primary/secondary contrasts.
2. Maintain a time-aware calibration experiment; the exploratory tree model's price-level bias and held-away performance make a future rolling/time-level adjustment and calibrated error intervals essential.
3. Keep the strict and broad deed cohorts available for sensitivity work, including a district-only fallback where GPS is absent. Evaluate error by primary/secondary market, area band, district, new-building key and held-away spatial region.
4. Preserve raw distance interpretability; PCA remains a completed comparison with documented minimal compression and no measured accuracy advantage here.
5. Add richer building/amenity information only using defensible sources and proven feature availability at inference. The legacy ablation establishes a reason to pursue this enrichment, rather than assuming legacy columns can be recovered in current listings.
6. Predeclare a fresh production evaluation protocol. The 2025 outcomes are now inspected exploratory evidence; they cannot be treated as an untouched model-selection holdout for Stage 3. Evaluate the final candidate on a frozen new/forward mature cohort once reporting-lag coverage is adequate, and retain separate development and spatial checks.

Stage 2 delivers reproducible explanations and comparisons of alternative methods; production valuation will be trained and evaluated in Stage 3. The [executed notebook](../NOTEBOOKS/02_Warsaw_Price_Drivers.ipynb) includes the data checks, all 18 district maps, distribution and correlation figures, regression contrasts, chronological and paired model tests, and exact grouped TreeSHAP explanations.
