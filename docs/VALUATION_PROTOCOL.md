# Stage 3 — valuation protocol

The target is deed price per square metre in PLN for a Warsaw apartment. The model estimates a transaction-equivalent value using area, market, district, calendar and the six original infrastructure distances. Asking prices, IDs and source quality flags are excluded. The latter remain visible at scoring. This extends the original hedonic and tree-based analysis to a repeatable valuation service.

## Locked design

- Use strict transactions from January 2023 onward. All comparisons use matching evaluation rows. The June–November 2026 archive is immature. January–May 2026 is the reserved evaluation window; 2025 was inspected in Stage 2.
- At each January, April, July or October origin, fit through the last complete month at least 180 days earlier. This is a conservative reporting-delay scenario because historical registry publication timestamps are unavailable. Evaluate 120 and 240 days as sensitivity scenarios on development data.
- Development folds are April–June, July–September and October–December 2024. Rank recipes by mean of fold/market MAEs; prefer the simpler recipe within 1% of the minimum. Freeze the recipe before the January–March and April–May 2026 evaluations.
- Compare hierarchical district/market/size median, standardized log-linear Lasso, XGBoost and CatBoost. Compare direct calendar features, flat composition-adjusted price level and capped extrapolated trend. Compare coordinate inclusion and separate market fits. Fit transformations only inside the training fold.
- The time-level adjustment uses a training-only ridge hedonic regression with market/month fixed effects and log area, district/market effects. Monthly reference levels use a 50 m² apartment in a fixed district. Extrapolation uses the median pairwise slope of the last six observed monthly levels, bounded to ±2% log price per month. A flat forecast is an alternative. This is a sensitivity-tested adjustment for stale transactions, not a forecast of weekly appreciation.
- Two scoring modes: geographic distances available and district-only fallback. Both use the same strict evaluation cohort, with geometry withheld in the latter. Unknown district or invalid area produces an explicit unavailable value.
- Calibrate symmetric 80% and 90% log residual bands using rolling January–June 2025 predictions. Use finite-sample quantiles separately by market (minimum 200, otherwise pooled). Evaluate actual coverage on both 2026 windows; temporal dependence and source lag limit formal coverage guarantees.
- Report MAE, RMSE, median absolute percentage error, signed bias, R², total-price MAE, interval width/coverage, district/market/size/month diagnostics, unfamiliar building performance and a spatially blocked test. Report paired building-cluster bootstrap uncertainty in MAE improvement. Repeat strict versus broad fitting on the final development fold.
- Refit the fixed recipe for production through May 2026, update calibration using matured chronological predictions. Score the latest developer week. Preserve original asking price for comparison only, source flags, and model explanations on the additive log-price scale. A transaction-equivalent estimate is a reference for further investigation; actual condition, floor, rooms and availability may differ.

## Reproduction

Locked data foundation: source revision `399ae1ed70a42d4d851a9fcbce94971aee2c3bfe`, as-of 2026-12-20. The workflow retrieves the validated data artifact or rebuilds it from this revision. The results manifest records versions, selection, data hashes and execution revision.
