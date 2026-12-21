# Warsaw Real Estate Weekly Intelligence — original implementation roadmap

**Historical planning record.** The seven original stages have been implemented. See the [portfolio case study](PORTFOLIO_CASE_STUDY.md) and [documentation index](README.md) for completed evidence. Follow-up work includes [operational recovery](OPERATIONAL_RELIABILITY.md), [independent local comparables](LOCAL_PEERS_FINDINGS.md), [valuation monitoring](VALUATION_MONITORING_FINDINGS.md), [predictive validation](PREDICTIVE_VALIDATION_FINDINGS.md), and the [buyer-facing product design](PRODUCT_UX.md).

## Research and product thesis

Warsaw apartment prices reflect location, infrastructure access, property characteristics and changes in the market. The original project investigates these relationships using preprocessing, geographic distances, correlation analysis, Lasso, SHAP and XGBoost. The weekly product extends that thesis to current developer price lists and actual deeds, with a transparent chain of evidence from the source record to the customer-facing observation.

The first customer is a buyer or individual investor comparing apartments in Warsaw. The intended decisions are whether a quoted price is plausible, which alternatives deserve inspection, and whether waiting or negotiating could be worthwhile. The initial cadence is weekly, using Sunday as the data cutoff and Monday as the proposed publication day. Daily upstream collection preserves the chronology of source changes. Weekly publication and model retraining are separate decisions.

## Work stages and portfolio evidence

| Stage | Research or engineering objective | Methods and decision criteria | Evidence visible in the repository |
| --- | --- | --- | --- |
| 0. Source baseline (completed) | Establish actual data coverage, grain, provenance and source limitations. | Catalog exhaustion, file-level retries, hash deduplication, market and calendar coverage, source delay, comparison against published benchmarks. | `live_data/audit_market.py`, GitHub `market-data/audit/`, previous notebooks and report. |
| 1. Modeling data foundation (baseline completed) | Reconcile archive deeds and WFS updates, reproduce weekly as-of developer candidates and share geographic feature definitions between training and scoring. | Explicit grain and keys, version reconciliation, eligibility flags, date validation, immutable source revision, exact coordinate distances, legacy feature audit, strict and broad transaction cohorts. | `ANALYTICS/prepare_data.py`, SQL, feature contract, data dictionary, reproducible manifest and `01_Weekly_Data_Foundation.ipynb`. |
| 2. Explore and explain Warsaw prices (completed) | Understand how location, access, size, market segment and time relate to residential prices. | Distribution analysis, stratified comparisons, missingness and selection analysis, Spearman correlation, Lasso, nonlinear SHAP; distinguish association from causal impact. Compare the legacy enriched 2023–24 offer cohort with the newer RCN and developer cohorts. | `02_Warsaw_Price_Drivers.ipynb`, [findings and decision record](PRICE_DRIVERS_FINDINGS.md), figures, feature coverage table, methodological decisions. |
| 3. Valuation research (completed) | Estimate price per square metre and total value for an apartment with available characteristics. | District/size median as a benchmark, log-linear hedonic regression and Lasso, XGBoost and CatBoost. Compare geography ablations and strict/broad cohorts; evaluate chronological holdouts, geographic blocks, MAE in PLN/m², median absolute percentage error and interval calibration. Train additional rich-feature experiments only on cohorts where those features exist. | `03_Valuation_Experiments.ipynb`, [model card and decision record](VALUATION_MODEL_CARD.md), experiment tables, time-split definitions, error diagnostics, SHAP and frozen model. |
| 4. Market index (completed) | Measure weekly changes for comparable developer apartments, and maintain a separate mature-period RCN transaction series. | Raw median as baseline, constant-composition hedonic adjustment and repeat-unit price changes. Compare sensitivity to mix, stale sources, property type and missing geography; report sample sizes and uncertainty. | `04_Market_Index.ipynb`, [methodology and validation](MARKET_INDEX_FINDINGS.md), candidate index versions, district trends, sensitivity and external BaRN comparison. |
| 5. Repricing and short-horizon outlook (research completed) | Test whether observed price reductions and market trends are predictable. | Unit-week outcomes from subsequent observed prices, 30-day observation horizon, censoring and temporal splits. Compare empirical frequency, logistic regression and boosted trees using precision-recall, Brier score and calibration. For market direction, compare 4/8-week naive and statistical forecasts with walk-forward validation. Publish probabilities or predictions only if the evidence supports them. | `05_Price_Reduction.ipynb`, `06_Market_Outlook.ipynb`, [research decision record](REPRICING_OUTLOOK_FINDINGS.md), labels, backtests, calibration and release gates. |
| 6. Opportunity screen (completed) | Translate model outputs into a useful shortlist. | Rank by observed asking price versus calibrated valuation interval, property/identity quality, freshness and price trajectory. Analyze ranking stability and cases where the score can mislead. Explicitly record units with uncertain availability. | `07_Opportunity_Screen.ipynb`, [methodology and validation](OPPORTUNITY_FINDINGS.md), ranking sensitivity, buyer shortlist, peer comparisons and search CLI. |
| 7. Weekly product (implemented) | Produce a repeatable, decision-oriented market briefing. | Weekly run uses frozen as-of data, validated models, market index and quality gates. Show market and district summaries, price drivers, valuations, detected price reductions, shortlist and outlook. Track model/retraining revisions, source freshness and coverage. | [Public weekly report](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/), [service documentation](WEEKLY_SERVICE.md), default-branch scheduler, immutable report archive and model monitoring. |

## Analytical hypotheses and method decisions

The following are planned tests whose results will determine later choices. They give the portfolio reader an inspectable research agenda before model results exist.

| Question | Planned evidence | Why this method matters |
| --- | --- | --- |
| How much does fine-grained location contribute beyond district alone? | District/size baseline, progressively add coordinates and transport distances, compare time-holdout error and geographic-block error. | Separates the predictive value of spatial engineering from the baseline location proxy. |
| Are the effects of proximity, size and infrastructure approximately linear? | Conditional plots, Spearman correlation, regularized hedonic regression and boosted-tree SHAP dependence. | The original correlation, Lasso and SHAP analyses cover complementary linear and nonlinear associations. |
| Do correlated infrastructure variables benefit from dimensionality reduction? | Inspect correlations and grouped VIF, compare standardized linear features with a PCA-on-distance-block experiment inside the training pipeline. Compare model errors and attribution granularity. | Preserves the original PCA idea as an evidence-driven modeling choice; retain an interpretable feature representation for customer-facing explanation. |
| Which property characteristics add information beyond location and metraż? | Legacy feature-rich cohort ablation using rooms, floor, building age, condition, materials and amenities; evaluate a core-only versus richer model where those columns are truly observed. | Shows what was learned from the historical research, quantifies the cost of sparse contemporary source fields and informs feature acquisition. |
| Do primary and secondary deeds require separate models? | Shared model with a market feature versus segment-specific models, evaluated on equal time windows and segments. | Enables comparison of predictive quality while retaining separate market distributions. |
| Is observed price growth explained by changes in offer mix? | Raw weekly median, repeat-unit changes and a fixed-composition hedonic index. Evaluate coverage and sample thresholds by district and cohort. | A quality-adjusted comparison helps avoid interpreting a shift toward expensive units as a general increase in values. |
| Does price-cut classification add useful information? | Historical observed-price labels with a 30-day horizon, censoring, temporal validation and same-unit grouping; compare empirical frequency, logistic regression and boosted-tree probabilities. | Establishes whether repricing signals improve over a simple historical base rate and whether predicted probabilities are calibrated. |

The legacy notebook's Keras preprocessing and XGBoost combination motivates a reproducible preprocessing pipeline experiment. The new comparison will fit imputers, scalers, encoding and any PCA exclusively on training data. We can reproduce the transformation using an appropriate pipeline implementation, compare it with a native tree preprocessing path, and retain the best validated approach with its recorded parameters.

For the valuation experiment we will pre-register a chronological holdout, spatial generalization check and strict/broad sale cohort sensitivity. MAE in PLN/m² and median relative error are primary metrics, with calibration and subgroup errors reported separately. Distinct test sets must reflect the source deed reporting delay. Candidate repricing and forecast models must beat transparent naive baselines on out-of-sample observations to be customer-facing.

## Decision log standard

Each stage documents the decision before the result is known. Every new analytical notebook starts with the business question, data population and hypothesis, then presents alternative methods where relevant, reasoning for the choice, executable calculations, evidence, uncertainty, limitations and the next decision. Experimental results are saved even when a more complex approach fails to improve the baseline. Evaluation splits and metrics are fixed before comparing models. Any chart used in the eventual customer report must trace to its transformation and source definition.

The original notebooks and historical data remain available in `NOTEBOOKS/`, `RAW_DATA/`, `PREPROCESSED_DATA/` and `MODEL/`. Their feature engineering is a methodological starting point. The original price model includes the calculated `SquareMeterPrice` in its predictors while also predicting that value, so the existing reported error requires re-evaluation under an explicit feature contract and out-of-time validation. This is a documented improvement opportunity in the portfolio story.

## Weekly product specification

- **Market overview** follows comparable prices, documented price changes, source activity and observed stock across the reporting week.
- **District intelligence and price drivers** shows geographical patterns, infrastructure and model explanations with sample-size context.
- **Valuation and shortlist** helps buyers compare observed asking prices with transaction-based valuation intervals, recent price movement and competing candidates.
- **Repricing and outlook** includes probabilities or forecasts only after the respective experiments pass their quality evaluation.
- **Confidence and methodology** explains the source cutoff, price grain, missing data, status limitations, benchmark and model error.

Commercial hypothesis: a recurring weekly shortlist and valuation briefing reduces the time required to monitor several developer websites and helps a buyer prioritize inspections and prepare a price discussion. A portfolio demo should show a clear decision journey and demonstrate how the models create that information. Price reduction probability is a probability of an observed advertised repricing event, with no sale label. Transaction availability is delayed, and an offer disappearing from the dataset may have several causes.

## Initial implementation boundary (historical)

The first implementation completed the Stage 1 baseline and its reproducible evidence. The executed notebook and validation manifest are linked in the data-foundation document. Later stages depend on the measured populations and feature feasibility established here. Generated Parquet artifacts are reproducible from the data branch and remain outside the code history; compact validation evidence can be versioned. The weekly product is developed on a dedicated branch before integration with the existing ingestion workflow.





