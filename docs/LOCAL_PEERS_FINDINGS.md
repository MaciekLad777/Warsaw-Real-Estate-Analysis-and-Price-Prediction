# Local comparable apartments — methodology and validation

**Decision (21 December 2026).** Adopt a 2 km, size-adjusted, equal-developer asking-price reference and require agreement with the transaction-equivalent valuation for the peer shortlist. The conservative inspection list and empirical valuation intervals retain their original definitions. The archived 20 December report retains its published methodology; the updated weekly service uses this refinement from its next edition.

## Why revisit the ranking?

The original Stage 6 district/size median is transparent and useful as broad market context, but economically different microlocations share a district. A developer with many apartments can dominate a unit-weighted median, and the subject and its own developer can enter the denominator. The final audit found 2,033 of 2,093 legacy asking-price alerts above the modeled transaction-equivalent point estimate. We examined whether better comparable selection reduces this disagreement, using the [fixed protocol](LOCAL_PEERS_PROTOCOL.md).

## Comparable construction

For each eligible apartment, search the same week's observed primary-market offers in a 2 km straight-line radius using a Warsaw local tangent plane and a KD-tree. Retain areas within subject area / 1.25 through subject area × 1.25. Exclude the subject developer entirely, require an explicit residential type, usable coordinates, source age ≤7 days, valid area/price, and no price or location conflicts. Collapse identical developer/location/area/price profiles. Require at least 10 profiles and 3 other developer groups. Compute the median asking PLN/m² within each developer and then the median of those developer medians. An unsupported reference is missing; the service exposes that missingness and supplies no fallback alert.

The reference is independent of the subject's own asking price. A 10% gap means (1 − subject asking PLN/m² / local reference) ≥ 0.10. This threshold carries forward Stage 6 for continuity. A comparable can be in a different administrative district; boundaries do not determine the distance. The weighting prevents a seller's numerous units from mechanically dominating the reference.

## Observed asking-price validation

Three development weeks (22 and 29 November, 6 December 2026) and two retrospective test weeks (13 and 20 December). Mean coverage and median absolute percentage error (MdAPE) averaged by week, with error measured on the same supported subjects for all five methods. Mean eligible population 12,548 in development and 12,910 in test, with mean common-support populations 4,427 and 5,106 respectively.

| Method | Dev coverage | Dev common MdAPE | Test coverage | Test common MdAPE |
|---|---:|---:|---:|---:|
| Legacy district/size | 100.0% | 5.74% | 100.0% | 5.79% |
| Local 1 km / 20%, unit median | 35.2% | 7.31% | 39.5% | 7.79% |
| Local 2 km / 25%, unit median | 81.9% | 7.63% | 83.9% | 7.49% |
| **Local 2 km / 25%, developer median** | **81.9%** | **6.82%** | **83.9%** | **7.02%** |
| Local 3 km / 25%, developer median | 96.1% | 7.20% | 96.1% | 7.24% |

The legacy comparison includes same-seller and subject prices, so its lower reconstruction error measures a partly self-influenced reference. The development rule required ≥60% coverage and minimized matched-support MdAPE among independent methods, preferring balanced variants within 5% of the best. The selected method met this rule and retained the lowest error among new methods on the retrospective weeks. The 1 km method was too sparse; 3 km improved coverage at the cost of broader geography and slightly higher matched error. The selected reference had a mean weekly median of 178.5 distinct profiles and 6.5 other developers in the retrospective weeks.

Full support and matched support are reported separately in [weekly validation](evidence/local_peers/actual_reference_validation.csv).

## Controlled discount experiment

Primary-market RCN deed prices serve as a controlled base. Independently inject −20%, −10%, 0%, +10%, +25% perturbations using three seeded replications in each of four historical windows. Detect the known ≥10% discount. For the independent methods, building/address groups proxy sellers because deed data does not identify developers. Metrics use synthetic asking observations from the same quarter, with all methods evaluated on their own supported cohort and on common support. The test period (January–May 2026) is retrospective and overlaps previously studied transaction history.

| Method | Dev AP (common) | Test AP (common) | Test top 1% precision | Test top 10% precision | Test coverage (own) | Test AP (own) |
|---|---:|---:|---:|---:|---:|---:|
| Legacy | .743 | .752 | 60.0% | 84.0% | 100.0% | .653 |
| Local 1 km | .753 | .768 | 77.8% | 84.2% | 58.6% | .768 |
| Local 2 km | .731 | .746 | 61.9% | 80.7% | 84.8% | .651 |
| **Balanced 2 km** | **.731** | **.753** | **77.6%** | **81.9%** | **84.8%** | **.622** |
| Balanced 3 km | .723 | .724 | 74.6% | 80.4% | 92.1% | .601 |

Means across six replications per split. Common-support retrospective top-1% precision improves over the legacy reference, while common top-10% precision and own-support AP decline. The result supports local comparability but provides mixed evidence on discount detection. The selected method is justified primarily by independent local asking-price reference quality under the prespecified coverage rule. [Full synthetic evidence](evidence/local_peers/synthetic.csv).

## Decision-layer validation on actual offers

20 December frozen vintage, 12,957 source/valuation-eligible units.

| Reference | Supported | ≥10% below peers | Above valuation point | At or below valuation point |
|---|---:|---:|---:|---:|
| Legacy | 12,957 | 2,093 | 2,033 | 60 |
| Local 1 km | 5,276 | 1,036 | 990 | 46 |
| Local 2 km | 10,946 | 1,930 | 1,910 | 20 |
| **Balanced 2 km** | **10,946** | **2,187** | **2,125** | **62** |
| Balanced 3 km | 12,469 | 2,720 | 2,653 | 67 |

The chosen method covers 84.5% of source- and valuation-eligible units. 97.2% of its peer alerts still sit above valuation. The peer benchmark alone cannot establish attractive transaction value. On Wola, the balanced method supported 938 of 1,018 eligible units and generated 175 alerts versus 325 under legacy; all of its Wola alerts were above the valuation point. See [market-wide](evidence/local_peers/latest_signal_comparison.csv) and [district evidence](evidence/local_peers/district_comparison.csv).

### Product rule

- **Priority inspection:** source eligibility and asking price at or below the empirical lower 80% transaction-equivalent reference.
- **Valuation watchlist:** asking price below the point estimate and within the uncertainty range.
- **Peer + valuation:** source eligible, supported local reference, local gap ≥10%, and asking price ≤ valuation point. Rank by local gap, then 4-week reduction and stable unit ID for ties. Diversify using the existing limits of two candidates per project, four per developer, and one per identical comparison profile.
- **Local price context:** local gap ≥10% and asking price above the point estimate. Display both gaps and independent support; these are context for investigation.
- Insufficient local references remain unavailable, with counts visible.

The frozen integration run yielded 62 concordant units, seven diversified candidates across four districts, 2,125 divergent units and zero priority candidates. The original valuation tiers were exactly preserved over every row. [Seven buyer candidates](evidence/local_peers/concordant_shortlist.csv) and [separate market context sample](evidence/local_peers/divergent_context_sample.csv). The first Mokotów candidate is offered at PLN 13,896/m² versus local reference PLN 24,000/m²; valuation PLN 15,007/m² and lower 80% PLN 11,904/m². This is a review case, with a large local contrast but only a 7.4% model-point gap.

## Limits and ongoing evaluation

Observed listings are asking prices, and deed observations represent signed transactions without verified matching offer identities. No realized saving, true transaction discount, or causal effect is established. Building proxies are imperfect developer substitutes in RCN. Comparables do not control for finish, exposure, floor, construction stage, parking, offer conditions or seller incentives, and one developer may operate through separate legal entities. A direct, quality-controlled offer/deed linkage would permit prospective outcome validation. Monitor supported share, independent developer counts, guardrail disagreement, and the behavior of underserved districts with each new weekly vintage.

Reproduce methodology with the GitHub [local peer research workflow](../.github/workflows/local-peer-research.yml). Input revision 399ae1ed70a42d4d851a9fcbce94971aee2c3bfe, frozen date 2026-12-20. Tables and notebook record the fixed recipes and empirical results. Local reference implementation tests cover own-seller exclusion, weight balance, exact-profile deduplication, support, geographic and size constraints and invalid target handling. The integration uses the same production scoring and shortlist entry points as the weekly service.
