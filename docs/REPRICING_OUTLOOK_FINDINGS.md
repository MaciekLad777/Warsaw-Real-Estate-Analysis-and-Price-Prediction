# Stage 5 — repricing and short-horizon outlook: research decision record

**Release:** 20 December 2026. **Decision:** preserve the fitted research models and experimental signals, withhold individual probabilities and statistical market forecasts from commercial publication until prospective validation. The evidence supports a transparent descriptive pricing monitor and a flat planning scenario for the market direction. The Stage 6 shortlist can use observed price changes and the independently validated Stage 3 valuation, while prospective forecasts accumulate evidence.

**Subsequent audit:** [Corrected predictive validation and prospective monitoring](PREDICTIVE_VALIDATION_FINDINGS.md) supersedes the order-dependent top-decile precision and expands observability/calendar checks. Original model decisions and archived evidence remain available.

## Reproducible research

[Locked protocol](REPRICING_OUTLOOK_PROTOCOL.md) · [Price reduction notebook](../NOTEBOOKS/05_Price_Reduction.ipynb) · [Market outlook notebook](../NOTEBOOKS/06_Market_Outlook.ipynb) · [Source foundation](DATA_FOUNDATION.md) · [Stage 4 index](MARKET_INDEX_FINDINGS.md) · [Original experiment workflow](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50653481155).

The frozen input is the Stage 1 foundation, source revision `399ae1ed70a42d4d851a9fcbce94971aee2c3bfe`, and the Stage 4 matched-unit index. The analysis can be repeated in GitHub Actions using the same as-of snapshot. The workflow retains full held-out probabilities and latest research scores as artifacts; compact evidence is versioned in Git.

## 1. Recorded price reduction model

### Target and population

One eligible unit-week is an origin at which a buyer observes an advertised price. The binary label records a reduction of at least 1% in PLN/m² relative to that price in the next four weekly snapshots (28 days within a 30-day observation horizon). A later observation must retain unit and developer identity, area within 2%, and a newer source snapshot. Missing subsequent listings do not indicate sale or unchanged price. The primary outcome measures a **recorded** cut under the available price-list coverage. A no-cut origin with incomplete follow-up is separately identified, and the restricted observable cohort includes positive origins or four subsequent valid observations. The latter is a selection-sensitive retrospective diagnostic.

The label audit contains 430,050 mature origins with 10,435 cut events (2.43%). At a 0.5% threshold there are 10,775 positive origins; at 2% there are 9,755. There are 360,541 fully observed origins (8,926 positive), 46,870 partial (1,509 positive), and 22,639 absent follow-up (zero observed positives by definition). These are repeated unit-weeks; they cannot be interpreted as counts of distinct homes or independent price decisions. [Label audit](evidence/repricing/label_audit.csv).

The model uses available geography and log area from the original project alongside current asking price, relative price versus same district/size peers, developer observed stock, quality flags, unit observation history, observed repricing and rolling developer price-change features. The prior Stage 3 model was fitted to a later snapshot, so its predictions are excluded from early historical feature construction. All feature inputs are available at the origin, while labels only enter fitting after the entire future window matures. Unit and developer IDs are excluded from feature estimators. The empirical developer benchmark uses smoothed past, mature labels with 100 global-rate pseudo-observations, defaulting to the global rate for an unseen developer.

### Development experiments

Development fold 1 uses 105,687 mature training origins and evaluates 56,263 origins from March 1 to April 19. Fold 2 uses 170,514 mature training origins and evaluates 53,563 origins from May 3 to June 21. Their latest training label availability dates are February 22 and April 26, respectively. All compared recipes share the same origins and definition of a cut. The evaluation counts 1,001 and 1,214 positive origin labels in the respective folds.

| Method | Mean weekly Brier ↓ | Mean weekly average precision ↑ | ROC AUC ↑ |
| --- | ---: | ---: | ---: |
| Logistic, static features | .019840 | .0587 | .6330 |
| Developer empirical prior | .019853 | .0600 | .7518 |
| Global empirical rate | .019927 | .0203 | .5000 |
| XGBoost depth 5 | .020165 | .0846 | .7392 |
| Logistic, history + static | .020746 | .0748 | .6689 |
| XGBoost depth 3 | .021550 | .0792 | .7285 |
| CatBoost depth 6 | .023972 | .0913 | .7319 |
| CatBoost depth 4 | .029966 | .0838 | .7297 |

Brier score is the mean squared probability error. Average precision captures ranking under the rare-event imbalance; ROC AUC by itself does not quantify the probability of a useful alert. The static logistic fit achieved the best Brier result, but the simpler global empirical rate was only 0.44% higher, within the locked 1% tie preference. It is the prespecified selection. The history ablation improved logistic average precision while worsening Brier, and boosting improved discrimination without consistently accurate probabilities. This distinction motivates testing a separately identified ranking challenger.

Platt calibration was fit only to August 2–September 6 out-of-time predictions (44,147 origins, 769 events). A constant score cannot become discriminative via calibration; it adjusts only the probability level. A frozen refit as of October 11 was tested across October 11–November 22, with a fully mature four-week follow-up window. The October–November test was reserved before recipe choice.

### Holdout and deployment gate

The holdout contains 70,238 origins and 2,057 positives (2.93%). A global model calibrated to a lower August–September event rate produced 1.71%, showing temporal changes in probability levels. The developer benchmark had 0.07649 AP and its highest decile had 9.95% precision, 3.40× the holdout event rate. Its predicted mean was 2.03%; it also underpredicted during early October and overpredicted the first November expansion weeks. The October 11 cohort has 7.64% observed event rate, versus 0.81% on November 15 and 1.88% on November 22. Among previously unseen developers, the developer benchmark AP equals the observed 0.98% base rate by design. These are substantial distribution shifts.

The chosen calibrated rate had Brier .028576 versus .027873 for the developer prior (Brier skill −2.52%). The conditional 95% paired developer-cluster bootstrap interval for Brier difference is [−.000141, +.001592], across 245 developers. All five predeclared release gates failed. The complete-observable test subset contains 38,648 origins with 5.32% event rate, compared with 2.93% in the full test. This is selection sensitivity, not a population event-rate correction. No probability publication is authorized by this experiment. [Holdout metrics](evidence/repricing/holdout_metrics.csv), [subgroups](evidence/repricing/holdout_subgroups.csv), [reliability](evidence/repricing/reliability.csv).

### Follow-up ranking experiment

The post-validation ranking analysis chooses the feature-based recipe with highest development AP, CatBoost depth 6. This is an exploratory objective distinct from the original Brier-led selection. CatBoost uses 350 iterations, learning rate .05, L2 leaf regularization 6 and native district categoricals. The same calibration and evaluation windows are retained, and the inspected test is explicitly reused. It must not be presented as a fresh confirmatory holdout. The challenger is preserved for prospective testing alongside the empirical developer prior; the original publication gate is unchanged. The calibrated challenger achieved AP .08204, ROC AUC .7071, Brier .028009, and top-decile precision 6.86% (2.34× lift). It improved AP over the developer prior (.07649) and log loss (.12729 versus .13091), but the prior retained lower Brier (.027873) and higher upper-decile precision (9.95%). For previously unseen developers the challenger AP was .06731 versus .00978 for the fallback empirical prior, an exploratory signal worth testing prospectively. In the complete-observable test subset its AP rises to .13247, while mean predicted probability (2.01%) remains well below the 5.32% observed event rate. The calibration discrepancy reflects coverage selection and temporal drift. The [follow-up workflow](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50653870394) finished successfully and the frozen research bundle includes all three models.

## 2. Short-horizon market outlook

The target is the cumulative change of the Stage 4 matched-unit asking-price index in four or eight weeks. The full weekly series comprises 67 index values. No-change, average drift, momentum, exponentially weighted drift, autoregressive AR(1) and direct regularized ridge were assessed. Direct ridge uses lagged 4/8-week index returns, recent return and observed cut/increase shares. All regressions and rolling statistics use only matured history at the forecast origin. Forecasts are retrospective using a single data vintage, which may not reproduce the exact historical public release.

| Method | Development MAE, 4w (pp) | Holdout MAE, 4w (pp) | Development MAE, 8w (pp) | Holdout MAE, 8w (pp) |
| --- | ---: | ---: | ---: | ---: |
| No change | .1370 | **.1438** | .3586 | **.1718** |
| Mean drift | **.0612** | .1855 | .1616 | .3318 |
| Momentum | .1030 | .2215 | .3118 | .4817 |
| EWMA | .1075 | .1809 | .2434 | .4512 |
| AR(1) | .0613 | .1909 | **.1611** | .3370 |
| Ridge | .0664 | .1955 | .2196 | .3370 |

Selection was frozen from the development origins (16 common 4-week origins and 15 common 8-week origins): mean drift for 4 weeks and AR(1) for 8. The 13 and 9 later test origins are overlapping, with respectively four and two disjoint windows; uncertainty is approximated by a circular moving-block bootstrap of paired MAE differences. Four-week skill against no-change is −28.9% (difference interval −.089 to +.151 pp); eight-week skill is −96.1% (difference interval +.092 to +.238 pp). The four-week selected 80% interval covers 76.9% of test origins; eight-week selected 80% coverage is 66.7%. Results do not meet the publication gate. The eight-week experiment also lacks the minimum three disjoint test horizons. A no-change scenario was the strongest holdout benchmark for each horizon and is the appropriate neutral planning assumption in this release.

For research transparency the exploratory 20 December forecasts were +0.133% to January 17, 2027, with empirical 80% range −0.139% to +0.405%, and +0.270% to February 14, with range −0.188% to +0.729%. These are experimental model outputs, with publication fields deliberately blank. The neutral scenario is 0% and does not constitute a prediction of realized prices. [Forecast metrics](evidence/outlook/forecast_metrics.csv), [origin-level forecasts](evidence/outlook/rolling_forecasts.csv), [release gates](evidence/outlook/summary.json).

## 3. Integration and future validation

The frozen repricing bundle scores 15,194 latest eligible developer units; its publication field is missing for every row until validation passes. The weekly product can provide observed reprice direction, frequency, size, source age, valuation comparisons and descriptive trend. Record timestamped prospective price scores and index forecasts each week before outcome availability; after enough new mature origins, evaluate calibration, ranking lift and benchmark performance without additional tuning. Test separate developer histories, source completeness and future availability without confusing the observable event with actual negotiation or sale. Missing apartment features and partial price-list coverage remain material limitations. More than one market regime is required for a confident forecast.

Reproduce the two analyses from the repository root:

```bash
python -m ANALYTICS.repricing_research --data generated-data --index docs/evidence/market_index/weekly_offer_index.csv --out generated-research/stage5/repricing --as-of 2026-12-20
python -m ANALYTICS.market_outlook --index docs/evidence/market_index/weekly_offer_index.csv --out generated-research/stage5/outlook
```

Frozen model: [research bundle](../MODEL/weekly_repricing/repricing_model.joblib), [scoring entry point](../ANALYTICS/score_repricing.py), [release manifest](evidence/repricing/summary.json).

