# Stage 6 — opportunity screen: methodology and validation

**Release:** 20 December 2026. **Purpose:** help a buyer prioritize new-build Warsaw apartments for comparison and inspection using a deed-price reference, the uncertainty range, observed offer prices and auditable source quality. Three distinct lists are available: priority inspection, below-model-point-estimate watchlist, and below-peer-asking-price comparison. A row is an observed price-list candidate and its current availability still needs verification.

## Evidence and executable system

[Predeclared protocol](OPPORTUNITY_PROTOCOL.md) · [Executed notebook](../NOTEBOOKS/07_Opportunity_Screen.ipynb) · [Ranking implementation](../ANALYTICS/opportunity_screen.py) · [Research validation](../ANALYTICS/opportunity_research.py) · [Buyer search CLI](../ANALYTICS/find_opportunities.py) · [Stage 3 valuation model card](VALUATION_MODEL_CARD.md) · [Stage 5 research decision](REPRICING_OUTLOOK_FINDINGS.md).

The full output, including excluded candidates, is saved as `all_opportunities.parquet` in the completed workflow artifact. Compact tables and the current source-linked lists are versioned in Git. The manifest records the Stage 1 source revision, exact code revision and frozen valuation-model SHA-256. [Manifest](evidence/opportunities/summary.json).

## 1. Decision criteria and ranking formula

The Stage 3 primary geographic model obtained a 9.51% median absolute percentage error and broad empirical 80/90% intervals on the reserved historical deed cohort. It uses size, market, district, access to the six original infrastructure types and a temporal price-level adjustment. The screen does not use asking price in the model. Instead it uses asking price after the model returns the transaction-equivalent estimate. The Stage 5 repricing candidate probability and direction forecasts failed their publication gates, so this screen uses observed past price changes only.

Let `ask` be the observed asking PLN/m², `V` the model estimate, and `L80`, `L90` the lower empirical valuation references. A positive point gap `1−ask/V` describes the asking price relative to the modeled reference. A positive conservative gap `1−ask/L80` indicates that the price lies below even the lower 80% interval boundary; the 90% lower reference identifies a stronger signal. Display values in both unit and total PLN terms, with total-price and area provenance.

| Score | Rationale |
| --- | --- |
| Cheapest price | Transparent cost-only benchmark, favors low-price areas |
| Peer gap | Asking-price discount to current comparable district × size group; falls back to district/city for thin cells; does not control all apartment qualities |
| Point gap | Price relative to transaction-equivalent reference |
| Conservative gap | Point comparison with interval uncertainty accounted for |
| Standardized log gap | Price gap in units of log-price uncertainty |
| Illustrative composite | Point gap plus 0.25 times recent observed markdown, small penalties for lower-quality geography, source age and inferred area |

**Final inspection ordering:** source quality first, conservative threshold second, and descending conservative gap. Observed four-week markdown breaks exact ties. This prioritizes reference-value margin and keeps the model's uncertainty visible. The same primary geographic model uses a common market-level log interval radius; within that mode the point, conservative and standardized transformations are monotonic, so identical ranks are expected. The important distinction is the threshold and interpretation, rather than a new source of ranking information. Source and data quality checks are gates with reasons rather than arbitrary composite weights. The additional composite method shows whether adding weight to price reductions is useful; results below support keeping realized price history visible as evidence and tie-break, because lowering from an overpriced starting point does not guarantee attractive current value.

### Eligibility and statuses

Source age ≤14 days, valid unit/developer, area 15–250 m², price 5,000–100,000 PLN/m², no latest price conflict or >5% discrepancy between advertised total and area × unit price. For priority inspection, require ≤7-day source age, explicit apartment classification, reliable geo valuation, valid location and district. Missing total price may be inferred and flagged. Inferred area and unknown availability are explicitly flagged. The system keeps all records with review reasons.

- Strong reference gap: asking ≤ lower90.
- Priority inspection: asking ≤ lower80, above lower90.
- Watchlist: asking below point estimate but within the empirical interval. This is a candidate for comparison and an invitation to verify particulars, with uncertain real discount.
- Market comparison: asking at or above point estimate. It can still qualify for the separately labelled peer comparison if at least 10% below current district/size asking median.
- Verify first, unavailable valuation or excluded: not eligible for priority, with reason and source flag retained.

Diversified shortlists allow at most two apartment comparisons per project/address and four per developer, with one representative per identical observable developer-location-area-price profile. Distinct unit IDs sharing a price and size profile may be genuine separate units; their counts remain visible in the full output. This controls repetitive comparisons without claiming they are duplicates. If fewer candidates pass the criteria, the shortlist is shorter than its maximum 20.

## 2. Validation with known synthetic discounts

There is no trustworthy linked offer-to-sale truth, so direct realized-discount validation is impossible with our data. Instead the research reconstructs the original Stage 3 primary-market evaluation windows (January–March and April–May 2026), fitting the selected geo and district recipes through their 180-day maturity cutoffs and using January–June 2025 out-of-time calibration. All scored deeds receive synthetic asking prices with controlled price adjustments; the true simulated discount is known relative to the deed price. An independent-draw scenario and a price-conditioned composition scenario test different patterns, each with five seeded replicates per origin/mode. The target is simulated discount ≥10%. Stage 3 has already inspected this deed population, so this is a retrospective controlled experiment, not an untouched holdout or proof of real offer savings.

[Ranking results](evidence/opportunities/synthetic_ranking.csv) and [threshold diagnostic](evidence/opportunities/synthetic_thresholds.csv).

The geo ranking prioritizes deeply discounted synthetic candidates over simply cheap price, while peer price comparison has stronger broad top-decile performance. The mean results across the 20 controlled geo replicate/origin combinations are as follows.
 
| Method (geographic evaluation) | Average precision | Precision top 1% | Precision top 10% | Spearman |
| --- | ---: | ---: | ---: | ---: |
| Cheap price | .538 | 60.9% | 61.6% | .565 |
| Peer gap | **.628** | 60.4% | **69.6%** | .689 |
| Point gap | .606 | **73.1%** | 63.9% | .677 |
| Conservative gap | .606 | **73.1%** | 63.9% | .677 |
| Standardized gap | .606 | **73.1%** | 63.9% | .677 |
| Composite | .606 | **73.1%** | 63.9% | .677 |

| Geographic synthetic threshold | Selected share | Precision | False-positive rate | Recall |
| --- | ---: | ---: | ---: | ---: |
| Point gap ≥ 0 | 47.2% | 47.8% | 33.3% | 87.6% |
| Conservative (lower80) gap ≥ 0 | 10.4% | 63.8% | 5.2% | 26.9% |
| Strong (lower90) gap ≥ 0 | 6.3% | 62.1% | 3.5% | 15.4% |

The 80% lower reference reduces the synthetic false-positive rate by 84.5% relative to the point positivity rule; observed precision varies by replicate/origin between 49.8% and 78.3%. The equivalent district-only point and conservative methods gave AP .572, versus .606 for geo; top-1% precision was 67.5% versus 73.1%. This quantifies the benefit of the location-specific reference under the experiment. Composite weight has no effect on synthetic data because there are no observed price histories in the deed cohort. The real sensitivity experiment evaluates those price-history weights separately.
The peer benchmark is therefore retained as a distinct view. Conservative selection reduces false signals dramatically compared with point-gap positivity, trading recall for precision. A particularly strict lower90 threshold has lower false-positive rate but lower recall and does not materially improve average precision on the synthetic outcome. The 80% reference is a reasonable inspection gate; the 90% tier remains additional context. Constant market-specific interval factors make point and standardized scores equivalent in the matched synthetic modes. Differences in real observed property-condition and project characteristics, and asking-to-deed timing remain untested.

## 3. Real historical rank validation

The real weekly experiment refits the fixed Stage 3 recipes with a 180-day deed maturity cutoff for each origin, using only historical snapshot prefixes to derive recent price changes. For each adjacent pair an identical as-of model is used, isolating ranking dependence on changes to the observed unit list and asking prices. Early historical dates (March, June, September) provide no candidates jointly meeting explicit-type and usable-geo requirements. This is source coverage evidence, not zero potential market opportunities. Five later adjacent week pairs (15 Nov, 22 Nov, 29 Nov, 6 Dec, 13 Dec) have common eligible candidates and were added descriptively after observing earlier source sparsity. Four-week follow-up is computed only for mature cohorts. No later offer data train the historical rank, and disappearance cannot establish sale. Earlier historical dates lack full quality comparable to the current source coverage.

The conservative top-100 common-unit Jaccard averages .973 (compared with .874 for the peer gap), and rank Spearman on continuing units averages .997 (peer .973). Overall top-100 list Jaccard is .784 (peer .725); this accounts for changing eligibility. These are stability metrics, not market-return accuracy. Across the two mature, non-empty historical origin cohorts, all 200 conservative top-100 origin rows were subsequently observed and none recorded a ≥1% cut. The peer lists had 187 subsequent observations, three recorded cuts and 13 absent. These are repeated origin rows, with small samples and overlapping follow-up. Neither ranking systematically predicted price reductions in this descriptive comparison. [Historical ranking stability](evidence/opportunities/historical_stability.csv), [observed follow-up](evidence/opportunities/historical_followup.csv), [sensitivity](evidence/opportunities/ranking_sensitivity.csv).

## 4. Current output and robustness — 20 December 2026

| Current candidate tier | Units |
| --- | ---: |
| Screened candidate universe | 15,233 |
| Passed strict inspection quality criteria | 12,957 |
| Strong/priority valuation gap | **0** |
| Within interval but below point estimate | 73 |
| Market comparison | 12,884 |
| Verify first | 1,439 |
| Unavailable valuation | 798 |
| Excluded | 39 |

The watchlist is a subset of the 73 below-point-estimate units. Diversification yields 13 representatives from seven developers and six districts, with seven candidates still passing a PLN 800,000 budget and 40–80 m² filter. The peer comparison finds 2,093 source-eligible units at least 10% below the current district/size asking median, and presents 20 diversified examples with both peer and transaction-equivalent differences displayed. A high-end concentration in certain observed offers, particularly Wola, can inflate peer medians: Wola's 80–120 m² sampled median is 48,391 PLN/m², while a 1.569m PLN 80.41 m² unit appears 59.7% below this median but 14.2% above the model point estimate. It is a peer-relative comparison alone. Record these conflicts to prevent treating low relative asking price as a verified discount to transaction value.

Zero conservative signals persist under ±5% and ±10% uniform shifts to model estimates and the stricter two-day freshness restriction. A uniform model shift changes the magnitude and threshold of gaps without changing their order. The top-100 ranks are identical for point, conservative, standardized and default composite scores; increasing markdown weight to .5 changes only two positions out of the selected 100 (Jaccard .961). Restricting to directly observed area leaves only 80 eligible units and no overlap with the original top 100; all 13 watchlist representatives have inferred area. District-only fallback would flag 47 seemingly positive conservative gaps among 1,435 candidates, showing why precise location is important to the inspection gate. Under mixed coverage those estimates are verify-first comparisons. The conservative top 100 remains unchanged after removing the largest observed developer; it spans eight developers before diversification. Peer and model top-100 Jaccard is .005, demonstrating distinct signals.

### Illustrative buyer comparison

A price-list record in Białołęka, Cieślewskich/Ornecka, advertises a 50.37 m² apartment for PLN 503,650 (9,999 PLN/m²). The model reference is 10,460 PLN/m² with lower80 of 8,298 PLN/m², so asking price is 4.41% below the point estimate but within the range. The observed four-week price-list change is −19.44%, making the price history useful for a buyer to verify. The area is inferred and current availability unverified. It belongs on the watchlist, and the current estimate cannot establish a 4.41% realized discount. Exact unit provenance and model contributions are provided in the CSV evidence.

- [Latest conservative shortlist](evidence/opportunities/latest_shortlist.csv) (empty by the locked quality threshold).
- [Below-point-estimate watchlist](evidence/opportunities/latest_watchlist.csv).
- [Current peer asking-price comparison](evidence/opportunities/peer_comparison_list.csv).
- [Budget example](evidence/opportunities/budget_watchlist.csv).
- [Exact model attribution examples](evidence/opportunities/shortlist_explanations.csv).
- [Completed cloud research run](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50655899306).

## 5. Search and inspection workflow

The full parquet preserves the review flags, point and lower valuation gap, modeled total and lower/upper reference ranges, actual one/four-week repricing, source snapshot URL, unit/developer ID, district, street, comparison-profile count and availability flag. The latest strict priority file may be empty; its absence of rows is an explicit outcome. The below-point-estimate watchlist and peer comparisons are separately named. SHAP decomposition of shortlisted valuation estimates is additive in log-price space and records the model's market-level component; it explains the estimate rather than establishing property-specific causality.

To regenerate and search the frozen release for a buyer with 800,000 PLN and 40–80 m², from the repository root:

```bash
python -m ANALYTICS.find_opportunities --data generated-data --model MODEL/weekly_valuation/valuation_model.joblib --out generated-research/buyer --as-of 2026-12-20 --max-price 800000 --min-area 40 --max-area 80 --watchlist
```

Remove `--watchlist` for the conservative inspection list. Following the [local comparable refinement](LOCAL_PEERS_FINDINGS.md), use `--peer-comparison` for concordant local and valuation signals or `--peer-context` for divergent local price context. The historical evidence below/above retains the original methodology. `--district`, `--limit`, and `--no-diversify` support alternative buyer preferences. The model date cannot be later than the requested scoring date; prospective weeks can be scored with the frozen model while the age is explicitly recorded. The research executable allows historical reproducibility:

```bash
python -m ANALYTICS.opportunity_research --data generated-data --model MODEL/weekly_valuation/valuation_model.joblib --out generated-research/opportunities --as-of 2026-12-20
```

The commercial product should expose the reference ranges, offer provenance and a verification step. Weekly publication, scheduled report generation and historical vintage tracking are the next integration stage. The present system deliberately retains research evidence irrespective of whether the current week produces a strong signal.

