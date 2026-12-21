# Valuation monitoring and model refresh — findings and operating policy

**Release decision, 21 December 2026.** Retain the current December 20 valuation bundle. Deploy weekly model-quality monitoring and a quarterly review cadence. Refit evaluation is triggered by age, persistent deed error or input population changes, conditional on new mature evidence. Automatic model replacement is disabled. [Protocol](VALUATION_MONITORING_PROTOCOL.md) · [Frozen model card](VALUATION_MODEL_CARD.md) · [Refresh experiment](evidence/valuation_monitoring/refresh_backtest.csv).

## 1. What is observable, and when?

A current offer is an asking-price observation. It is not a known sale label. RCN deed prices are dated transactions, but their publication timestamps and linkage to individual developer offers are unavailable. We therefore separate immediate weekly input/coverage checks from delayed actual-deed error measurement.

The production model was released 20 December 2026 and trained through 31 May 2026 (91,671 strict geolocated deeds). At the December 20 frozen report, the mature contiguous registry frontier is still 31 May. Accordingly there are **zero supported full post-release deed months**. Monitoring truthfully records awaiting outcomes. A January 2027 deed can be evaluated once its entire month is nominally mature and independently supported in the registry (roughly July 2027 at the earliest). The true availability delay can be longer.

The frozen model is replayed on deed dates after its release and after registry maturity. It uses its original parameters and calibration, with exact model hash, registry revision and evaluation date. This is a delayed, release-locked evaluation of unseen transaction dates with features known when deeds are retrieved. It cannot certify offers' final prices or recreate an actual per-offer prospective prediction. Registry revisions create a new evaluation vintage; old reports remain immutable.

## 2. Compare update schedules before selecting a policy

The refresh research reproduced the Stage 3 strict geolocated deed population (91,671 training-eligible records through May 2026 and 13,229 January–May 2026 evaluation deeds). At each historical origin, training stops at the last full calendar month ≥180 days before that origin. The production recipes remain fixed. The same test rows are scored by all three policies, using common fixed interval calibration from April–June 2024 out-of-time residuals available before the January 2025 anchor. The 2025 origins are the development period; 2026 January–May is the retrospective verification period, previously studied in Stage 3. No new untouched holdout claim is made.

| Policy | Development mean MAE | Retrospective test mean MAE |
|---|---:|---:|
| Stay frozen from Jan 2025 | 3,489 PLN/m² | 5,313 PLN/m² |
| Refit semiannually | 2,691 PLN/m² | 2,423 PLN/m² |
| **Refit quarterly** | **2,587 PLN/m²** | **2,379 PLN/m²** |

Mean MAE assigns equal weight to origin/market/mode cells. Quarterly is 3.9% lower than semiannual in development and 1.8% lower in test. Relative to the deliberately aged frozen model, quarterly reduces test MAE by 55.2%. This last aggregate improvement is driven heavily by stale secondary-market extrapolation and must not be interpreted as the typical improvement for the commercial primary-market model.

| Test segment | Frozen MAE | Six-month refit | Quarterly refit |
|---|---:|---:|---:|
| Geographic primary | 2,339 | 2,256 | 2,227 |
| Geographic secondary | 9,165 | 2,460 | 2,381 |
| District primary | 4,436 | 2,551 | 2,529 |

Geographic primary MAE improves by 4.8% relative to the aged frozen model and 1.3% relative to six-month refit. Quarterly primary test MdAPE is 9.56%; mean origin 80%/90% interval coverage is 85.6%/92.7%. In 2025 the frozen primary geographic model actually has lower MAE than quarterly (2,158 vs 2,438), while the quarterly policy improves the secondary and district segments. In 2026 the aged model's secondary median relative bias averages +54.0%, with only 19.8% mean 90% interval coverage. Market-level extrapolation can become hazardous. Review every quarter, and make the replacement conditional on independently measured improvement. [Segment results](evidence/valuation_monitoring/refresh_segment_summary.csv) · [Monthly diagnostics](evidence/valuation_monitoring/refresh_monthly_diagnostics.csv).

## 3. Immediately available production health

The 20 December replay reproduced 15,233 observed units and the archived valuation tiers and point estimates exactly. The reference baseline contains the original offer distribution, tied to the active model SHA-256. Coverage is 94.66% overall and 85.23% geographic. The feed has 99.07% inferred area; that is a pre-existing limitation shown in the diagnostic.

For every new week, calculate fixed-bin population stability index (PSI) for area, six infrastructure distances, district, valuation mode and inferred area. Fixed release deciles, explicit missing/other bins and half-observation pseudocounts make comparisons stable under sparse bins. A PSI of 0.25 or more prompts investigation. A five-percentage-point fall in estimation/geographic coverage or increase in inferred-area share also prompts investigation. The baseline intentionally matches observed developer offers, since primary deed and listing populations naturally differ. For each new model release a new matching baseline is required. PSI is a distribution-change indicator; it is not error, evidence of causal drift, or a statistical significance test. Calendar-time features are intentionally excluded from PSI because time advancing is expected.

The latest frozen report has zero shift flags when compared against the reference itself. No subsequent production week has yet been evaluated. The [release baseline](evidence/valuation_monitoring/offer_reference.json) and [full frozen monitoring record](evidence/valuation_monitoring/frozen_weekly_monitor.json) are versioned.

## 4. Delayed quality diagnostics

| Metric | Review guardrail |
|---|---|
| MAE (PLN/m²) | Above 125% of the original segment holdout MAE |
| Median signed relative bias | Absolute value above 5% |
| 80% empirical interval | Coverage below 75% |
| 90% empirical interval | Coverage below 85% |

Also record MdAPE, mean signed PLN/m² error and interval widths. Use disjoint complete calendar months, minimum 300 observations per mode/market. District diagnostics begin at 100 and flag systematic bias and interval undercoverage; district MAE is presented without applying the pooled benchmark. The latest two consecutive supported monthly cohorts must exhibit the same flag for persistent escalation. An unsupported month interrupts evidence; a recovered latest month clears persistence. Store full history and provenance even after flags clear. These are engineering review tolerances, fixed before the cadence replay, not calibrated statistical alarms.

Historical Stage 3 sanity check: 15 supported month/segment cells (January–May 2026), one isolated primary geographic bias flag in April (−5.05%), zero persistent alerts. This retrospectively reuses the known holdout. Controlled unit tests simulate large input shifts, missing features, out-of-range values, a coverage loss, sparse samples, systematic bias, interval failures, maturity cutoffs and recovery. Their purpose is to verify the monitor's logic, not to estimate false-alarm rates at scale. [Historical guardrail replay](evidence/valuation_monitoring/historical_guardrail_replay.csv).

## 5. Champion–challenger review

At each weekly run the service records four states of evidence: reference availability, offer input flags, delayed deed cohort availability, and review status. Trigger a review at 90 days since release, on persistent deed flags, or on offer drift. Require at least three new contiguous mature registry months since the active training cutoff before requesting a challenger. With insufficient data, record investigation/waiting status and preserve the existing model.

The [challenger evaluator](../ANALYTICS/valuation_challenger.py) uses the matching monitoring/source/model vintage. Select three complete post-release mature months; fit the same recipe on the information cutoff 180 days before the first evaluation month. Require three genuinely new training months relative to champion. Score the exact frozen champion and challenger on the same deeds and use the same frozen calibration to isolate the effect of refitting. Each month must meet 300 observations in each required segment.

Release-review gate:

- At least 5% equal-segment MAE improvement.
- No segment with more than 5% MAE degradation.
- Absolute median relative bias ≤5%; 80%/90% empirical coverage ≥75%/85%.
- Paired building-cluster bootstrap evidence of lower primary geographic MAE (upper 95% limit for challenger minus champion below zero).

Passing the gate marks a candidate eligible for review, not promotion. A final version needs a separately documented calibration/release decision, new model/reference hashes, unchanged feature contract, scoring regression and rollback bundle. If calibration is changed, use disjoint pre-evaluation matured residuals and validate again on independent later data. Current source snapshots may contain historical revisions that were unavailable at the simulated origin; numerical evidence remains retrospective until prospectively locked registry vintages accumulate.

Because the current registry frontier predates the release, a real challenger test cannot yet run against future deeds. The executable gate returns waiting status instead of forcing a new fit. The weekly publication automatically writes summary and detailed aggregate diagnostics to the report archive and preserves model hash. The dashboard displays offer coverage, input flag count, review state and delayed MAE only when a supported post-release cohort exists. Existing historical pages retain their original vintages.

## Cloud automation and validation

The weekly publication workflow runs the monitor with the active frozen bundle and source revision. A separate [challenger-review workflow](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/workflows/valuation-challenger-review.yml) checks the latest published quality record each Tuesday at 11:37 UTC (or on manual dispatch). It downloads the exact archived source revision and verifies the active model hash before preparing data. It evaluates only when the monitor asks for challenger review; the three-month independent-window gate may still defer training. It uploads the review JSON as a 90-day workflow artifact. It has read-only repository permission and no production deployment or model-write step.

- [Cadence research and frozen integration run 50890157089](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50890157089): exact 2026 release scoring and tiers matched the earlier artifact; the monitoring reference matched and zero post-release deed cohorts were correctly recorded.
- [Final safeguards run 50891047415](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50891047415): ten logic tests passed. A controlled synthetic future-deed fixture included December and March observations outside the January–February mature evaluation. Exactly 1,800 eligible model/market/deed evaluations remained; the monitor detected persistent +20% median bias and interval undercoverage in all three segments. The full isolated weekly report built successfully and the challenger CLI returned waiting status on real current data. The frozen model hash was verified unchanged.
- [Default-branch challenger scheduling check 50891481882](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50891481882) completed successfully. The archived 20 December report predates monitoring, so the scheduler correctly deferred all expensive preparation and evaluation until a monitored publication requests review.
- The [legacy valuation research workflow](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/workflows/valuation-research.yml) now watches its actual modeling modules rather than every valuation utility; rerunning the historical experiment preserves generated artifacts without replacing an already frozen bundle.

## Reproduce

Run the frozen [GitHub validation workflow](../.github/workflows/valuation-monitoring.yml). For an operational challenger assessment, use the quality JSON generated by the same weekly foundation and the active model:

```bash
python -m ANALYTICS.valuation_challenger --data generated-data \
  --quality report-history/monitoring/2026-12-20/valuation_quality.json \
  --model MODEL/weekly_valuation/valuation_model.joblib --out challenger-review
```

The guardrail sanity check uses the Stage 3 held-out predictions from the original valuation research artifact. Reproduce the compact table from that Parquet file with:

```python
import pandas as pd
from ANALYTICS.valuation_monitor import cohort_metrics
p = pd.read_parquet("generated-research/valuation/holdout_predictions.parquet")
p["month"] = pd.to_datetime(p.valuation_date).dt.to_period("M").astype(str)
p = p[(p["mode"] != "district") | p.market.eq("primary")]
rows = [r for r in cohort_metrics(p) if r["district"] is None]
pd.DataFrame(rows).to_csv("historical_guardrail_replay.csv", index=False)
```

The evaluator writes a machine-readable review result. The current champion is never overwritten by the monitor, research replay or challenger. Subsequent research runs preserve artifacts separately from the active release.
