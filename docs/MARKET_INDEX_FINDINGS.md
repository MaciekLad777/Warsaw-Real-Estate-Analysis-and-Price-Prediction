# Warsaw Market Price Index — methodology and validation results

**Research release:** 20 December 2026. **Headline:** weekly matched-unit developer asking-price index. **Transaction context:** monthly quality-adjusted primary and secondary RCN deed-price indices. All price measurements are nominal PLN/m². The product describes observed developer price-list revisions and mature deeds separately, so a buyer can distinguish a change in price from a change in the observed stock.

## Evidence and reproducibility

[Predeclared protocol](MARKET_INDEX_PROTOCOL.md) · [Executed notebook with figures](../NOTEBOOKS/04_Market_Index.ipynb) · [Reproduction code](../ANALYTICS/market_index.py) · [Weekly index](evidence/market_index/weekly_offer_index.csv) · [Monthly transaction indices](evidence/market_index/monthly_transaction_index.csv) · [Execution manifest](evidence/market_index/summary.json) · [Successful research workflow](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50648878814).

The analysis extends the district, size and infrastructure methodology of the original project and Stage 2/3. It uses the same validated Stage 1 foundation, with source revision `399ae1ed70a42d4d851a9fcbce94971aee2c3bfe`. The manifest identifies input file hashes and exact execution revision. The first run encountered 78 foundation observations missing developer identity; all estimators now exclude those rows from common eligibility, preserving a consistent clustered comparison. The final execution succeeded, including notebook execution and an external comparison.

## 1. Data and estimand

The foundation has 500,729 identifiable unit-week price-list observations from August 2025 through December 2026. The display base is 14 September 2025, when the broad eligible sample first exceeded 1,000 apartments and 20 developers (4,510 units). Earlier observations remain in the coverage table. Each candidate must have a persistent unit and developer key, an area of 15–250 m², price of 5,000–100,000 PLN/m², source age no more than 14 days and no price conflict. The bounds limit unstable inputs; they do not establish exhaustive coverage. The observed sources lack an apartment-status field and historical explicit-apartment labels vary materially. In November 2026 the stock increased from about 7,500 to 15,000 observed candidates. The latest foundation week has 15,233 candidates, with 15,194 eligible for index measurement and 248 known developers after the filters.

A unit's asking price must be observed in two adjacent Sundays to enter the matched price index. The matched link uses stable developer identity, area variation within 2%, and price ratios between 0.5 and 2.0. There are 267 otherwise matched observations excluded by the stability filters across all comparisons; no ratio outliers were excluded. Unknown district is retained in the headline when identity allows, while district indices require the same known district in both periods.

## 2. Four methodological alternatives

| Method | Calculation and strength | Key limitation |
| --- | --- | --- |
| Raw median ratio | Median PLN/m² in each week; fast, interpretable level | Changes with the mix of offers, even if individual prices are unchanged |
| Stratified geometric link | District × area-band mean log price; common cells weighted by the mean of both weeks' count shares, renormalized | Unobserved heterogeneity within cells and loss of thin cells |
| Adjacent-period hedonic | OLS log price with squared log area, district and common developer fixed effects plus a current-week indicator; exponentiate period coefficient | Assumes stable characteristic premiums across the two weeks; misses floor, condition, project-level attributes |
| Matched unit | Equally weighted geometric mean of within-unit asking-price relatives | Excludes new and disappearing units from the price-change link; exposure to selection, identity and developer concentration |

For matched set M, the weekly price relative is `exp(mean(log(p_current / p_previous)))`. Weekly percentage change is 100 × (relative − 1). The chained index is the product of successive relatives multiplied by 100. This is an observed-unit weighted index, not a transaction-value-weighted or dwelling-stock-weighted index. Every link only uses the two adjacent price lists and cannot use a later record. A fixed-base level is meaningful only along an uninterrupted chain; future invalid links suppress a level and begin a clearly labelled new segment when reliable measurement resumes.

The literature distinguishes mix adjustment, hedonic modelling and repeat-property methods for constant-quality price measurement. Here a price-list match measures asking-price revisions, while the separate RCN hedonic index measures changing deed prices. [Eurostat, Handbook on Residential Property Price Indices](https://ec.europa.eu/eurostat/documents/3859598/5925925/KS-RA-12-022-EN.PDF).

## 3. Controlled and historical validation

Three historical reference weeks were subjected to six known-price-path experiments. The expensive-tilted synthetic sample retains all above-median units and approximately one quarter of below-median units. The prices either remain unchanged or rise uniformly by 1%. Results show how each estimator responds to severe changes in the observed composition. The matched method retrieves the known price relative to numerical precision because the retained unit price changes are observed exactly; this validates the calculation, not representativeness of the missing units.

| Method | Mean absolute deviation from known change (percentage points) |
| --- | ---: |
| Raw median | 15.316 |
| Stratified | 4.503 |
| Hedonic | 0.944 |
| Matched | **<0.000001** |

[Controlled stress tests](evidence/market_index/offer_stress_tests.csv). Real weekly observations provide a complementary stress test:

| Week ending | Eligible units previous → current | Raw median | Stratified | Hedonic | Matched |
| --- | ---: | ---: | ---: | ---: | ---: |
| 4 Jan 2026 | 5,216 → 7,460 | +1.94% | +0.32% | +0.06% | +0.01% |
| 8 Nov 2026 | 7,426 → 11,910 | −3.77% | −5.15% | −0.16% | −0.19% |
| 15 Nov 2026 | 11,910 → 13,361 | −1.64% | −4.24% | +0.44% | −0.03% |
| 22 Nov 2026 | 13,361 → 15,268 | +0.31% | +2.11% | +0.58% | +0.01% |

The November expansion demonstrates why broad median and district-cell measures require caution. Hedonic adjustment substantially mitigates composition shifts but can respond to changes in the sampled projects or latent characteristics. The last expansion left only 43.8% of the current units with eligible matches. The headline link passed the predeclared 35% hard minimum and carries the explicit low-overlap flag; it is a weaker measurement of the broader observed market that week.

**Selected headline: matched-unit geometric price index.** 65 of 66 weekly links pass all normal support checks, one passes with a caution flag, and none require suppression. The median matched sample is 6,701 apartments, with median support of 97.4% of current units and 97.6% of previous units; at least 48 developers enter every link. Maximum developer concentration is 16.8%, under the locked limit of 25%. A median of 97.8% of matched prices are effectively unchanged within ±0.1%, which confirms that weekly price-list revisions are sparse. Hedonic and raw are secondary comparison series, retaining both alternative interpretations. The differences between weekly methods and the cumulative index levels are explicitly available in the evidence table.

## 4. Uncertainty, sensitivity and district validation

For each weekly matched link, 400 bootstrap resamples draw developer clusters with replacement. This approximates dependence in developers' pricing decisions and estimates the uncertainty of the observed link conditional on the eligible data sources. It omits unobserved-market selection uncertainty. The results are descriptive rather than formal proof of market-wide change. 15 of 66 links have a bootstrap interval excluding zero under the specified empirical diagnostic, without multiple-testing adjustment.

| Robustness scenario | Median absolute difference vs headline (pp) | Mean absolute difference (pp) |
| --- | ---: | ---: |
| Source freshness ≤ 2 days | 0.001 | 0.003 |
| Area change ≤ 0.2% | 0.0005 | 0.002 |
| Known district in both weeks | 0.015 | 0.037 |
| Stable address-based identity | 0.015 | 0.035 |
| Explicit apartment in both weeks | 0.041 | 0.110 |
| Developer half 0 | 0.035 | 0.070 |
| Developer half 1 | 0.025 | 0.052 |

The median absolute difference between two deterministic developer halves is 0.058 pp (mean 0.122 pp, maximum 0.845 pp), illustrating sensitivity to pricing decisions even when the underlying calculation is stable. Developer equal-weight and largest-developer-excluded links are also retained each week. Explicit-apartment performance is less stable because the label was almost absent during October 2026; at least one extreme sensitivity difference is based on a thin selective sample. Area provenance is especially important: in the latest week, only 138 matched observations from four developers have directly observed area in both weeks and their change is +3.18%. That subgroup cannot represent the headline population. Observable-area provenance and source documentation remain important limitations. See [weekly sensitivity](evidence/market_index/weekly_sensitivity.csv) and [coverage by week](evidence/market_index/offer_coverage.csv).

District links require ≥50 matched units, ≥5 developers, ≥35% match coverage on both sides and no developer contributing >50%. On 20 December, 15 districts meet the criteria; Ochota and Rembertów have insufficient developer support, and the remaining district has no eligible matched pair for publication. The district evidence records suppressed values as missing. [District links](evidence/market_index/district_weekly_links.csv) and [district chained segments](evidence/market_index/district_weekly_index.csv) preserve the local history and four-week movements when the links are continuous.

## 5. Separate RCN transaction index

RCN deeds support 41 mature monthly observations per market from January 2023 to May 2026 inclusive. In the 180-day maturity scenario, June onward is excluded at the December cutoff. The strict transaction cohort has 42,496 primary and 48,861 secondary observations after the price and area eligibility rules. Each month has at least 442 primary and 813 secondary transactions. Drawbacks of combining the markets include different price dynamics, sales mix and reporting lags; the customer sees two separate series.

The candidate hedonic estimator retains log area, squared log area, district and six log-distance variables from the original project's geography research. A separate rolling adjacent-month fit estimates a time-dummy coefficient; chaining those log relatives yields a constant-observed-quality index. The approach avoids the need to identify verified physical-unit repeat sales across registry versions. It uses a broad set of recent geolocated deeds and has a comparable estimation recipe in both markets.

Synthetic transaction experiments independently tilt the sample toward more expensive districts and impose 0% or +1% price changes. Mean absolute deviation is 7.485 pp for raw median, 0.162 pp for stratified, and 0.174 pp for hedonic. Stratification has slightly lower average synthetic deviation, but in real primary-market monthly links the common supported cells cover as little as 43.4% of the previous and 44.6% of the current cohort, versus the full eligible sample in the hedonic fit. The hedonic method also incorporates infrastructure distances and continuous area, with no arbitrary cells. These trade-offs favor hedonic as the contextual transaction index; stratified and raw series remain in the evidence. The conditional building-cluster bootstrap uses the fixed fitted adjustment as a diagnostic; it omits uncertainty in re-estimating the coefficients and incomplete registry coverage. All measured months passed the sample-size gate. [Transaction stress tests](evidence/market_index/transaction_stress_tests.csv).

### External BaRN comparison

We retrieved the official NBP BaRN XLSX on 20 December and retained the Warsaw aggregates and source hash. The NBP survey uses observation quarters shifted a month earlier than calendar quarters. Its primary-market figures are mean transaction prices; the secondary-market workbook reports both mean prices and quality-adjusted dynamics. BaRN incorporates multiple information sources, including registry data, so its overlap with RCN limits statistical independence. Results are cross-source consistency checks, not forecast errors or exact tests against a population index. There are 12 comparable quarterly changes for each matched convention.

| NBP observation-quarter comparison | Hedonic RCN | Raw RCN | Stratified RCN |
| --- | ---: | ---: | ---: |
| Primary vs NBP mean — absolute difference (pp) | 2.719 | 7.529 | 3.918 |
| Secondary vs NBP mean — absolute difference (pp) | 0.736 | 0.671 | 1.004 |
| Secondary vs NBP hedonic — absolute difference (pp) | 1.502 | 2.002 | 1.472 |
| Secondary vs NBP hedonic — correlation | 0.755 | 0.713 | 0.738 |

The primary-market comparison is weaker (0.165 correlation against shifted NBP means), plausibly reflecting different mix, contract/report timing and adjustment. It must remain labelled research context. The secondary hedonic series corresponds more closely to NBP's quality-adjusted direction (75% agreement, correlation 0.755) with comparable absolute deviation to stratification. The secondary raw series follows NBP mean prices more closely, as expected for composition-sensitive measures. A stronger benchmark would require common record-level coverage, consistent structural features and prospective vintages. [NBP source workbook](https://static.nbp.pl/dane/rynek-nieruchomosci/ceny_mieszkan.xlsx), [extracted reference](evidence/market_index/nbp_reference.csv), [comparison metrics](evidence/market_index/nbp_comparison_metrics.csv).

## 6. Example weekly market publication — 20 December 2026

| Metric | Value |
| --- | ---: |
| Headline index (14 Sep 2025 = 100) | **102.218** |
| Matched change, 1 week | **+0.039%** |
| 95% developer-cluster interval | −0.008% to +0.118% |
| 4-week linked change | +0.020% |
| 13-week linked change | +0.087% |
| 52-week linked change | +2.112% |
| Eligible current price-list units | 15,194 |
| Matched units / developers | 14,248 / 237 |
| Current-sample overlap | 93.8% |
| Current advertised median | 17,100 PLN/m² |
| Raw median weekly change | +0.588% |
| Matched reductions / increases (>0.1%) | 0.919% / 0.898% |
| New / disappearing eligible IDs | 904 / 1,173 |

The matched change is effectively flat at weekly resolution and the interval includes zero. A buyer can observe that the cross-sectional median increased while most matched individual price lists were unchanged (98.18%); the difference is a reason to compare specific homes, not evidence that the whole city's values rose by 0.59%. On the latest mature deed month, May 2026, the primary index is 143.60 (+1.96% month-on-month) and the secondary index 128.56 (+0.37% month-on-month), each relative to January 2023 = 100. Their last observed deed medians are 16,604 and 16,721 PLN/m² respectively. Both mature indices have a different date and population from the current asking-price index and should be displayed that way.

## 7. Operational use

Run the index pipeline against each weekly prepared foundation. The research output contains all four weekly links, eligibility and uncertainty signals, district trends, inventories, two transaction index variants and reference comparisons. Source snapshots and registry revisions may revise reconstructed past observations; persist original publication data revisions and compare changes against the prior published vintage before replacing history. The data pipeline's daily downloads continue independently of this weekly calculation. Stage 7 will integrate the weekly scheduled publication, freeze published vintages and expose freshness, support flags and limitations in the client report. This release's workflow is an end-to-end research run on GitHub Actions, providing reproducible code and outputs.

```bash
python -m ANALYTICS.market_index --data generated-data --out generated-research/market_index --as-of 2026-12-20
python -m ANALYTICS.benchmark_market_index --reference docs/evidence/market_index/nbp_reference.csv --index generated-research/market_index/monthly_transaction_index.csv --out generated-research/market_index
```

