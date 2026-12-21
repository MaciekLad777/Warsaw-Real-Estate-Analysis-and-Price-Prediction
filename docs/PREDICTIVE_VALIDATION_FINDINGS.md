# Additional predictive validation — observed price cuts and market outlook

**Decision, 21 December 2026.** Keep both predictive products research-only. The observable price-cut monitor, independent valuation and offer comparison remain the customer-facing features. Correct the ranking and observability metrics, evaluate new recency-based baselines and guarded forecast methods, and improve automatic evaluation of archived forecasts as new data mature. [Audit protocol](PREDICTIVE_VALIDATION_PROTOCOL.md) · [Original Stage 5 methodology](REPRICING_OUTLOOK_FINDINGS.md).

## 1. Ranking metrics: fix score ties

A top-decile metric must be invariant to row ordering. The original implementation sorted scores stably and selected the first rows at the boundary. When thousands of units have the same developer prior, or all units receive the same constant rate, this is a property of the export order, not predictive skill.

If the top k positions include A rows strictly above the cutoff and require r = k−A rows from an equal-score group of size T with E positive labels, expected positive selections from the tie are rE/T. Precision is the sum of those expected positives and positives strictly above the cutoff divided by k. Sharp best/worst boundary precision bounds account for all possible tie orderings. A constant score has expected precision equal to the observed base rate and lift exactly one. Fixed probability-range reliability bins also preserve equal scores; AP already handles ties by score group.

The original heldout population is retained: 70,238 unit-weeks, 2,057 recorded cut events. Every recorded label was matched exactly on unit key and origin after rebuilding the observation panel.

| Model | Original order-dependent precision | Corrected top 10% precision | Precision bounds from ties |
| --- | ---: | ---: | ---: |
| Constant global rate | 2.90% | 2.93% | 0.00–29.29% |
| Developer empirical prior | 9.95% | 9.79% | 8.91–13.37% |
| Calibrated global (selected) | 2.90% | 2.93% | 0.00–29.29% |
| Calibrated CatBoost challenger | 6.86% | 6.86% | 6.86–6.86% |

The developer prior has 1,644 observations tied at the decile boundary, while the CatBoost boundary has three. These bounds describe ambiguity from equal-score ranking; they are not sampling confidence intervals. The old published research notebook and tables remain the earlier vintage, with a clear link to the corrected results. The production monitoring and new research now use the tie-neutral metric. [Detailed ties](evidence/predictive_validation/repricing_tie_audit.csv) · [Fixed-bin reliability](evidence/predictive_validation/repricing_reliability.csv).

## 2. Incomplete follow-up: distinguish recorded events and price uncertainty

The primary training target remains a recorded ≥1% reduction within four weekly observation dates. This target can be evaluated under the available price-list coverage, but incomplete follow-up prevents identification of the latent actual price trajectory. Disappearance cannot be assumed to mean sale, unchanged price, or no reduction. Improve the complete-follow-up definition: require all four valid future weeks and four genuinely distinct source snapshot dates. Source age and stable identity alone are insufficient to establish four separate observations.

| Retrospective outcome interpretation | Unit-weeks |
| --- | ---: |
| All mature recorded origins | 70,238 |
| Four valid distinct newer source snapshots | 38,243 |
| Positive cut or four distinct snapshots (resolved) | 38,564 |
| Unresolved negative recorded outcome | 31,674 (45.10%) |

84 origins previously labeled as having four future weekly observations rely on a repeated source snapshot. Positive recorded events are unchanged. The recorded event rate is 2.93% for all origins, 4.54% within the fully distinct cohort, and 5.33% in the resolved cohort. Extreme identification bounds for a cut at one of the four scheduled snapshot dates run from 2.93% to 48.02% if every unresolved origin had an unobserved cut at one of those dates. Intraweek cuts and actual settlement prices are outside this bound. This deliberately broad envelope demonstrates the cost of missing outcomes. It is not a forecast or an estimated correction.

Unresolved follow-up varied sharply across test weeks, ranging from about 9% on 11 October to 74% on 8 November. These cohorts include changes in source coverage and observed stock. Conditioning on future observability can select different buyers' opportunities and cannot justify population-level calibration claims. [Weekly follow-up evidence](evidence/predictive_validation/repricing_observability.csv).

## 3. Repricing: additional recency-based candidates

Test six adaptive benchmarks using expanding, trailing 8-week and trailing 16-week histories of matured labels from before each origin. Each calendar origin uses only labels whose 28-day availability date is strictly before that origin. Developer counts are smoothed toward the corresponding global rate with 100 pseudo-origin observations. This design allows the model to respond to periods with changing rates without trusting an individual developer's few observations.

The 8-week developer prior wins the predeclared equal-week development Brier criterion (.019513); the 16-week developer prior has the highest development AP (.063913) among the six adaptive policies. The 16-week candidate is an explicitly exploratory ranking extension after the first replay. The development periods are 1 March–19 April and 3 May–21 June 2026. The October–November test is reused and is not new confirmatory evidence. [Adaptive development](evidence/predictive_validation/adaptive_development.csv).

| Model | Brier ↓ | AP ↑ | Top decile precision ↑ | Mean probability |
| --- | ---: | ---: | ---: | ---: |
| Original global calibrated | .028576 | .02929 | 2.93% | 1.71% |
| Original developer prior | **.027873** | .07649 | 9.79% | 2.03% |
| CatBoost challenger | .028009 | **.08204** | 6.86% | 1.94% |
| Adaptive 8-week developer prior | .028465 | .06573 | 9.28% | 2.58% |
| Adaptive 16-week developer prior | .028018 | .07809 | **10.16%** | 2.44% |

Pooled recorded endpoint, event rate 2.93%. Recency improved mean probability alignment, although the 8-week candidate had worse Brier, AP and top-decile precision than the frozen developer prior on the reused test. The 16-week candidate has slightly better pooled AP and top-decile precision but worse pooled Brier. Mean-week and pooled metrics differ because origin sizes and event rates vary; the 16-week candidate has mean-week AP .11388 and average top-decile precision 10.59%, compared with .10403 and 9.22% for the frozen developer prior. Preserve both adaptive models as prospective research candidates, not as customer rank probabilities.

On the fully distinct four-week cohort, the CatBoost challenger has AP .1240 and the 8-week prior has 12.67% top-decile precision; full-pool and resolved-cohort results change materially. Pooled Brier intervals from paired developer-cluster resampling do not establish superiority over the frozen developer benchmark. For the 16-week alternative, candidate-minus-benchmark Brier difference is +.000145 with 95% interval [−.000527,+.000879]; for the 8-week alternative it is +.000592 [−.000140,+.001379]. Repeated weekly rows and overlapping four-week labels are dependent. Report four disjoint origin calendar phase diagnostics, with just one or two origins per phase in this holdout. The conditional cluster bootstrap does not represent uncertainty over future regimes. [Corrected cohort metrics](evidence/predictive_validation/repricing_corrected_metrics.csv) · [Weekly metrics](evidence/predictive_validation/repricing_weekly_metrics.csv) · [Paired uncertainty](evidence/predictive_validation/repricing_paired_bootstrap.csv) · [Temporal phases](evidence/predictive_validation/repricing_disjoint_phases.csv).

**Decision:** retain the observed price-change feature. All tested probability candidates fail at least the Brier or paired confidence gate against the empirical developer prior. No observed test evidence authorizes a commercial cut probability or an opportunity-ranking feature.

## 4. Market outlook: calendar alignment, matched origins and regime sensitivity

The forecast horizon is a calendar 4 or 8 weeks from a Sunday observation. Reindex to a complete Sunday calendar. Any missing index week or segment break invalidates a target spanning the interruption. The model's history is restricted to the contiguous current segment, supported positive levels, and matured regression outcomes. Each method is evaluated on common forecast origins and paired with the no-change baseline on exactly the same dates. This prevents a model benefiting from a different evaluation population. Direct ridge now uses the same prepared features during weekly monitoring as historical backtests. It returns unavailable when current inputs or training support are missing.

Add half expanding drift, median expanding drift and trailing 13-week drift as low-complexity robustness checks. Previously declared dev dates and holdout dates were retained.

| Method | 4-week test MAE (pp) | 8-week test MAE (pp) |
| --- | ---: | ---: |
| **No change (0%)** | **.1438** | **.1718** |
| Mean drift | .1855 | .3318 |
| Momentum | .2215 | .4817 |
| EWMA | .1809 | .4512 |
| AR(1) | .1909 | .3370 |
| Ridge | .1955 | .3370 |
| Half drift | .1586 | .2381 |
| Median drift | .1547 | .2335 |
| Recent 13-week drift | .2156 | .4989 |

The additional robust drift variants improved some errors compared with the historical selected models, but the development winners remain mean drift for 4 weeks and AR(1) for 8. No non-flat model wins against the retrospective no-change benchmark. Do not select a new production recipe from inspected test performance.

### Effective test support

For each horizon, examine all calendar phases of disjoint windows; adjacent weekly origins share much of their future target. The original 13 four-week test origins contain only **3–4 disjoint horizons per phase**. Mean drift's relative skill is negative in every phase (−13.6%, −29.4%, −31.9%, −47.9%). The 9 eight-week origins contain just **one or two disjoint horizons** in each phase. AR(1)'s phase results vary widely, including one favorable phase with a single observation.

Mean drift's paired moving-block MAE-difference interval is [−.089,+.151] pp and AR(1)'s is [+ .092,+.238] pp. Both fail the release evidence requirement. The small number of independent horizons makes these intervals indicative only. Heldout 80% interval coverage is 76.9% and 66.7% respectively. [Matched forecast metrics](evidence/predictive_validation/outlook_matched_metrics.csv) · [Calendar phases](evidence/predictive_validation/outlook_disjoint_phases.csv) · [Forecast-level replay](evidence/predictive_validation/outlook_forecast_replay.csv).

## 5. Forward monitoring and recovery

The weekly service now archives the exact frozen probability model hash, origin price, area, unit/developer, snapshot date, source revision, original forecast index level and horizon. It scores the frozen selected, CatBoost, empirical developer and two adaptive research candidates before outcomes arrive. A subsequent weekly run searches all previously archived mature origins, rather than only the one maturing on that exact Sunday. Missed publication weeks can therefore be evaluated when the pipeline recovers. Already successfully evaluated origin records are immutable and deduplicated.

A matched outcome requires original unit/developer and stable origin observation (same original area, price and snapshot date). If a revised or missing origin cannot be matched, it is disclosed with explicit counts and bounds. Legacy origins have only identity available, so they are marked as legacy matching. Delayed evaluation records the originally planned target date and actual evaluation vintage. Outlook maturity requires a complete same-segment index path; invalid paths remain unavailable and may be checked after a source recovery. Both original and recalculated origin index levels are saved to expose source revisions.

Private research summaries track mean-week Brier, AP and neutral top-decile precision by model release or adaptive recipe, and matched market MAE vs 0% plus truly nonoverlapping origin counts. No individual score or experimental statistical forecast is exposed in the public report. The public report shows evaluated origin/horizon counts and the ongoing research-only status. Original published pages and model release artifacts remain unchanged.

At the frozen 20 December report the prospective outcomes after release are pending. New independent evidence accumulates under the scheduled workflow. Publication requires a fresh reviewed prospective evaluation against the original Brier/AP/lift/calibration/cluster gates for price cuts and the original matched skill/support/uncertainty criteria for market outlook, including disjoint phase stability. The retrospective test results alone cannot satisfy that requirement.

## Reproducibility

Input dataset 399ae1ed70a42d4d851a9fcbce94971aee2c3bfe, date 2026-12-20. The [predictive audit workflow](../.github/workflows/predictive-audit.yml) reproduces the corrected experiment from the pinned original heldout predictions and index. Compact tables are versioned in the repository. The [first audit run 50893528237](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50893528237) and [expanded gate and adaptive ranking run 50894391894](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50894391894) both completed successfully. The [integrated predictive monitoring run 50894890349](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50894890349) passed eleven predictive logic tests, four existing service-reliability tests, an isolated weekly publication and model-boundary assertions. It recorded 15,194 release-locked research-only scores for all five probability candidates and no premature outcomes. The [final CLI and production regression run 50895581767](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50895581767) also confirmed the original forecast CLI gives the same corrected phase counts, skill and research-only release decision as the audit, with the full isolated weekly pipeline succeeding again. The active repricing bundle and original outlook configuration are preserved; the historical experiment workflow retains regenerated research as artifacts and never overwrites an existing frozen bundle. The [executed audit notebook](../NOTEBOOKS/10_Predictive_Validation.ipynb) presents the ranking, observability, adaptive-model and calendar-window evidence.
