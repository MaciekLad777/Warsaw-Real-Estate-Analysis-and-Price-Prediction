# Valuation quality monitoring — evaluation protocol

**Protocol fixed before refresh replay.** The 20 December 2026 production bundle is frozen. Weekly re-scoring and model updating are separate. The data source lacks verified contemporaneous deed-publication timestamps and reliable offer/deed identity linkage. Deed evaluation therefore uses a 180-day maturity cutoff plus complete contiguous monthly support, and evaluates the frozen model on full calendar months after its release. This is delayed retrospective performance on actual deeds from unseen dates. It is not an observed sale price of a scored offer, and no December quality claim is supported.

## Monitoring

Each report calculates valuation coverage and input composition on the current comparable offer population. Fixed December release reference bins use deciles of area and six infrastructure distances, including missing values, plus district, valuation mode and inferred area categories. PSI uses fixed bin counts and a 0.5 pseudocount. PSI ≥0.25, a ≥5 percentage-point coverage decline, or ≥5 pp increase in inferred area indicates review. These are engineering heuristics, not tests of valuation error. Model hashes identify the reference; a changed bundle requires a matching reference.

Full post-release deed months, limited to the supported registry maturity frontier, receive the exact frozen model and frozen intervals. Use strict eligible known-district geolocated primary and secondary deeds. Evaluate geo primary, geo secondary and district primary separately (district-only replay on the same geographic deed cohort, not a population of missing coordinates). Measure MAE, MdAPE, signed bias, median relative bias, 80/90 interval coverage and width. A monthly release alert requires ≥300 deeds per market/mode; district diagnostics use ≥100. Flags: MAE >125% of historical Stage 3 held-out segment MAE, absolute median signed relative bias >5%, 80% coverage <75%, 90% coverage <85%. District comparisons omit pooled segment MAE flags. A persistent flag requires the same issue on the latest two consecutive supported disjoint months for each mode/market segment. Do not equate missing ground truth with good model performance.

## Update strategy replay

Keep production recipes fixed (geo XGBoost trend depth 6; district Lasso) and compare three update schedules:

- Frozen model fit at January 2025 origin.
- Expanding semiannual refit at January/July origins.
- Expanding quarterly refit at January/April/July/October origins.

Use fixed 180-day availability simulation at every fit; evaluate each policy on identical 2025 quarterly development and 2026 January–May retrospective test deeds. Freeze interval radii calibrated on April–June 2024 predictions from the model trained with that origin's lag; the residual period is nominally mature before January 2025. No holdout data enter contemporaneous fits. This is retrospective reuse of historically studied data, not a new untouched holdout. Use equal origin/mode/market mean MAE to compare policy performance, then subgroup results, bias and interval coverage. Do not automatically promote the replay winner. Thresholds and minimum support are operational guardrails and must be monitored prospectively.

## Review and promotion

Review at least every 90 days or on a persistent deed-quality flag or current offer-distribution flag. Require three new contiguous mature registry months since the active training cutoff before requesting a refit evaluation. If data are insufficient, keep the champion, surface the reason, and continue monitoring. Refit a challenger with the same feature contract using expanding mature data; compare champion and challenger on matched rolling-origin deeds, use calibration from earlier disjoint windows, and preserve a separate complete mature future evaluation period before promotion. Require a ≥5% improvement in equal-segment MAE, no >5% degradation in any supported market/mode, no material bias or interval undercoverage and positive paired building-cluster evidence. Recalibration must use independent matured residuals; update the reference baseline and model manifest atomically upon an explicit reviewed release. Retain prior bundle, hashes and published vintages. A scheduled review signal is not permission for automatic model replacement.
