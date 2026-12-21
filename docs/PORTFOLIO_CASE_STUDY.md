# Case study — from Warsaw price research to a weekly buyer intelligence service

[Open the product demo →](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/demo/2026-12-20/) · [Latest weekly report](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/) · [Research evidence index](README.md)

## 1. Product question and research origin

Buying an apartment involves repeatedly comparing developer price lists, local alternatives and market movements, often with incomplete information. I developed a weekly reporting and comparison service around three decisions.

1. What is changing in the observed Warsaw developer market?
2. How does a quoted price compare with a transaction-equivalent estimate and independent local alternatives?
3. Which properties fit a buyer’s budget and deserve further investigation?

The starting point was my original Warsaw housing research using 2023–24 advertisements. It calculated geographic distances, analyzed price correlations, explored structural characteristics, tested PCA, Lasso and XGBoost, used SHAP to examine nonlinear relationships, and presented a Power BI report. The later rework retained those questions while expanding source coverage, improving temporal and spatial evaluation, and turning the results into a reproducible service.

The product's primary users are individual buyers and investors. The research uses both primary and secondary realized transaction data for valuation and market context. The listing product focuses on developer apartments (primary-market asking prices).

![Buyer-focused production report](evidence/product_ux/desktop-overview.png)

## 2. Establish a trustworthy data foundation

The analytical population combines official developer price-list resources, municipal RCN archive transactions and WFS revisions, and the original geographic layers. Daily hosted ingestion preserves document hashes, dates, source IDs, normalized unit identities and retrieval checkpoints. The weekly foundation generates reproducible Sunday as-of unit observations alongside reconciled deed records.

| Measured population at the 20 December 2026 cutoff | Count |
| --- | ---: |
| Reconciled residential deed/unit records | 393,393 |
| Strict eligible deed candidates | 199,794 |
| Identified developer unit-week records | 500,729 |
| Distinct identified unit identities | 36,851 |
| Current observed developer candidates | 15,233 |

The raw population includes incomplete, special-term and geographically unavailable records. The modeling cohort is more restrictive, requiring valid deed dates, free-market/full-share transactions, usable features and applicable coverage rules. Identity, price, dates, stale observations and geographic joins receive explicit checks. Dataset preparation reproduced zero duplicate unit-week keys and zero future-dated effective or snapshot observations at this cutoff.

A crucial improvement was finding that the original exploratory model included its target, `SquareMeterPrice`, among its predictors. I established a new shared feature allowlist excluding transaction price from model inputs and using asking price only for the subsequent comparison. Train and inference use the same geographic feature definitions. The current performance claim comes from a distinct chronological validation.

[Data foundation](DATA_FOUNDATION.md) · [Feature contract](evidence/feature_contract.json) · [Pinned manifest](evidence/data_foundation_manifest.json) · [Executed notebook 01](../NOTEBOOKS/01_Weekly_Data_Foundation.ipynb)

## 3. Investigate price drivers before fitting the model

The main explanatory experiment uses 78,442 strict geographic deeds from 2023–2025 across 18 districts. I compared unadjusted correlations, hedonic estimates with building-cluster uncertainty, linear regularization and nonlinear models.

- Moving from 0.5 to 1.5 km from the metro had a raw association of −12.00% in price per square metre and a conditional hedonic association of −2.28%. The adjusted relationship differs by market segment.
- Adding proximity features to district, time and area inputs reduced out-of-time XGBoost MAE by 298 PLN/m² (10.6%) on 31,236 retrospective test deeds.
- Distance PCA required five of six components to capture 90% of variance and slightly worsened Lasso MAE.
- In a separate 6,679-record legacy asking-price test, richer structural/amenity features improved XGBoost MAE from 1,975 to 1,666 PLN/m².

The decision was to preserve the interpretable raw distance features and retain feature-rich historical evidence as a reason to acquire better contemporary structural data.

![Raw and adjusted hedonic contrasts](evidence/price_drivers/figures/conditional_price_contrasts.png)

[Protocol](PRICE_DRIVERS_METHODOLOGY.md) · [Findings and ablations](PRICE_DRIVERS_FINDINGS.md) · [Executed notebook 02](../NOTEBOOKS/02_Warsaw_Price_Drivers.ipynb)

## 4. Build and validate transaction-equivalent valuation

I compared a hierarchical district/market/size median, Lasso, XGBoost and CatBoost with alternative time-level treatments and market segmentation. Evaluation used chronological holdouts, geographic blocks, separate interval calibration and a conservative 180-day transaction reporting-delay assumption.

The geographic release uses XGBoost depth 6 with bounded market-time adjustment; the district-only primary fallback uses Lasso.

| Reserved primary geographic evaluation | Result |
| --- | ---: |
| 2026 deed observations | 6,684 |
| MAE | 2,209 PLN/m² |
| MdAPE | 9.51% |
| Median-reference MAE | 3,854 PLN/m² |
| Relative MAE reduction | 42.7% |
| Empirical 80% interval coverage | 90.7% |
| Empirical 90% interval coverage | 94.8% |

Building-cluster bootstrap evidence supports lower MAE relative to the median. Spatial and district diagnostics reveal residual local variation, including weaker interval coverage in Wola. The frozen model estimates 14,420 of the 15,233 observed December developer candidates. Historical deed test error and current offer uncertainty are reported separately.

[Protocol](VALUATION_PROTOCOL.md) · [Model card](VALUATION_MODEL_CARD.md) · [Experiment table](evidence/valuation/development.csv) · [Executed notebook 03](../NOTEBOOKS/03_Valuation_Experiments.ipynb)

## 5. Separate comparable price movement from offer mix

The cross-sectional median can change when more expensive inventory enters the observed population. I compared four approaches under controlled experiments which retain different price groups while imposing known individual price changes.

| Weekly asking-index estimator | Mean absolute deviation from known movement (pp) |
| --- | ---: |
| Raw median | 15.316 |
| Stratified | 4.503 |
| Hedonic | 0.944 |
| Matched unit | <0.000001 |

The matched-unit index cancels composition changes within observed pairs. Each real-world link also requires adequate developer and sample support, and receives developer-cluster uncertainty estimates. For RCN realized prices, separate monthly hedonic primary and secondary series retain measured characteristic controls. Their mature registry frontier is May 2026 at the December cutoff.

On 20 December, the developer asking median rose 0.588%, while the matched index moved 0.039% across 14,248 units from 237 developers. The difference is commercially important in interpreting weekly market movement.

[Protocol](MARKET_INDEX_PROTOCOL.md) · [Results and external NBP comparison](MARKET_INDEX_FINDINGS.md) · [Executed notebook 04](../NOTEBOOKS/04_Market_Index.ipynb)

## 6. Translate estimates into defensible apartment comparisons

The first ranking used valuation intervals and district/area asking medians. The audit exposed that 2,033 out of 2,093 legacy asking-price alerts were above the valuation point estimate.

Five comparable methods were tested: legacy district/area grouping, 1 km and 2 km neighborhood alternatives, and balanced 2 km and 3 km independent developer references. The chosen **2 km** balanced reference achieves 83.9% retrospective coverage and 7.02% common-subject MdAPE. The legacy method has lower reconstruction error with subject and same-seller influence. Synthetic rank accuracy evidence was mixed.

The final reference matches compatible apartment sizes, removes duplicate pricing profiles, excludes the subject developer, requires at least ten unique profiles from three other developers and assigns equal weight to seller medians. The shortlist requires both a local asking gap of at least 10% and an ask at or below the valuation point.

| Frozen 20 December snapshot | Count |
| --- | ---: |
| Observed developer units | 15,233 |
| Source/valuation eligible | 12,957 |
| Eligible with local-comparable support | 10,946 |
| At least 10% below independent local asking reference | 2,187 |
| Local signal agrees with model-point criterion | **62** |
| Divergent local price context | 2,125 |
| Diversified local-value review candidates | **7** |
| Conservative lower-80% priority candidates | **0** |

The empty conservative list is a real analytical outcome. Divergent local comparisons remain accessible as market context, with the independent references and uncertainty displayed together.

[Initial ranking](OPPORTUNITY_FINDINGS.md) · [Local comparables](LOCAL_PEERS_FINDINGS.md) · [Notebook 07](../NOTEBOOKS/07_Opportunity_Screen.ipynb) · [Notebook 08](../NOTEBOOKS/08_Local_Comparable_Validation.ipynb)

## 7. Evaluate predictive features before release

The candidate repricing models estimate a recorded advertised reduction of at least 1% in four weekly observations. I compared empirical rates, developer priors, logistic regression, XGBoost, CatBoost and adaptive histories. The follow-up audit corrects order-dependent score ties and requires distinct future source observations.

The reused retrospective test contains 70,238 origins and 2,057 recorded events. Incomplete follow-up leaves 31,674 (45.1%) unresolved negative recorded outcomes.

| Candidate | Pooled Brier | Average precision | Corrected top-decile precision |
| --- | ---: | ---: | ---: |
| Frozen developer prior | **.027873** | .07649 | 9.79% |
| CatBoost challenger | .028009 | **.08204** | 6.86% |
| Adaptive 16-week developer prior | .028018 | .07809 | **10.16%** |

Nine simple market forecast recipes were tested on the same calendar-aligned origins. No-change achieved the lowest retrospective MAE, .1438 pp over four weeks and .1718 pp over eight weeks. The short sample yields just three or four disjoint four-week horizons per phase and at most two eight-week horizons.

The release decision preserves the observed price-change monitor and neutral planning scenario while probability and forecast models accumulate prospective evidence. The test reuse, dependence and missing observations are part of the research record.

[Initial evaluation](REPRICING_OUTLOOK_FINDINGS.md) · [Additional validation](PREDICTIVE_VALIDATION_FINDINGS.md) · [Notebook 05](../NOTEBOOKS/05_Price_Reduction.ipynb) · [Notebook 06](../NOTEBOOKS/06_Market_Outlook.ipynb) · [Notebook 10](../NOTEBOOKS/10_Predictive_Validation.ipynb)

## 8. Production architecture and model lifecycle

```mermaid
flowchart TD
    A["Developer catalog and price lists"] --> D["Daily ingestion and source checks"]
    B["Warsaw transaction archive and WFS"] --> D
    D --> S["market-data: versioned facts"]
    S --> F["Weekly Sunday: as-of foundation"]
    G["Infrastructure and district geography"] --> F
    F --> I["Matched and hedonic indices"]
    F --> V["Frozen valuation and intervals"]
    F --> Q["Quality and source checks"]
    Q --> R["Independent local reference and ranking"]
    V --> R
    I --> U["Assemble buyer report"]
    R --> U
    F --> M["Origin-locked predictive research"]
    V --> H["Input drift and mature deed diagnostics"]
    M --> T["Matured monitoring and review"]
    H --> T
    U --> W["weekly-reports: immutable analysis vintage"]
    T --> W
    W --> P["GitHub Pages: live report and archive"]
    T --> C["Quarterly challenger review"]
    C --> Y["Reviewed release or retain champion"]
```

The default branch supplies the production schedule, the research branch contains code, executed notebooks and frozen model artifacts, the data branch preserves source states, and a separate publication branch stores public reports and research-origin monitoring records. Each report identifies its data revision and source status.

I tested timeouts in both transaction endpoints while offer ingestion succeeds, successful same-day recovery, missing-week index support and archive immutability. GitHub Actions retries unavailable sources and makes operational status visible separately from the analytical date.

Model updating is a different decision from weekly re-scoring. A retrospective cadence study compared frozen, semiannual and quarterly expanding refits. Across equal origin/mode/market cells the quarterly candidate had test MAE 2,379 PLN/m² versus 2,423 for semiannual and 5,313 for the deliberately aged frozen model. The aged secondary segment explains much of the aggregate improvement; geographic primary improvement versus frozen was a smaller 4.8% (2,339 → 2,227 PLN/m²).

The production control is a 90-day review, input drift/coverage diagnostics, and matured post-release deed evaluation. A qualifying challenger must pass MAE, subgroup, bias, interval and paired-building uncertainty safeguards before an explicitly reviewed release. At the frozen report date, post-release deed validation is waiting for the registry to mature.

[Service runbook](WEEKLY_SERVICE.md) · [Source failure and recovery evidence](OPERATIONAL_RELIABILITY.md) · [Refresh experiment and gate](VALUATION_MONITORING_FINDINGS.md) · [Notebook 09](../NOTEBOOKS/09_Valuation_Monitoring.ipynb)

## 9. Commercial proposition

The product demonstrates a recurring value proposition with a measurable buyer workflow. In the frozen 20 December edition, enter **PLN 800,000, 40–80 m²** in the [apartment finder](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/demo/2026-12-20/?view=peer&budget=800000&min=40&max=80#opportunities). It returns 27 matching observations and seven diversified alternatives. The user can compare three candidates, inspect the model interval and local reference, open the original developer price list, and export the complete result.

![Actual budget-filtered buyer comparison](evidence/product_ux/desktop-comparison.png)

One observed Białołęka apartment in the example asks PLN 503,650 (about 50.4 m², PLN 9,999/m²). The model point is PLN 10,460/m² with an empirical 80% range of PLN 8,298–13,187/m². Its local reference is PLN 12,794/m². The two gaps give the buyer separate evidence for inspection or a price discussion; the price and availability need developer confirmation.

| Offering | Intended buyer value | State |
| --- | --- | --- |
| Weekly market briefing | Track matched asking-price movements and mature transaction context across districts | Implemented public report |
| Personalized comparison workspace | Filter budget/area/district, compare valuation evidence, share searches and export candidates | Implemented demonstration |
| Paid buyer watchlist or recurring briefing | Receive relevant changes and comparison updates without repeating manual surveillance | Commercial hypothesis for a future pilot |
| Buyer or agent pilot | Measure search effort, relevance and inspection prioritization | Proposed validation |

A pilot would recruit homebuyers currently searching for a Warsaw developer apartment, record their baseline manual search time, then track weekly time-to-shortlist, verified candidate availability, number of relevant inspections, repeat use and willingness to pay. These are measurable product outcomes to pursue. The public demonstration establishes technical feasibility and coverage; customer usage and revenue require commercial validation.

[Product workflow and acceptance tests](PRODUCT_UX.md)

## 10. Validation and delivery

The repository retains evaluation protocols, data manifests, experiment tables, model hashes, executed notebooks and archived public outputs. Representative successful runs provide direct inspection points.

| Stage | Verified evidence |
| --- | --- |
| Data preparation and source contracts | [50638991822](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50638991822) |
| Price drivers and feature ablations | [50642668817](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50642668817) |
| Frozen valuation and scoring checks | [50647541778](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50647541778) |
| Source failure and recovery CI | [50884814753](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50884814753) |
| Independent local-comparable integration | [50887801763](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50887801763) |
| Valuation monitoring and challenger tests | [50891047415](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50891047415) |
| Predictive audit and weekly regression | [50895581767](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50895581767) |
| Buyer report browser checks | [50913762211](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50913762211) |
| Live Pages deployment | [50914593398](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50914593398) |

The product redesign was tested with actual data in desktop and mobile browsers, including exact filters, uncertainty rendering, comparison selection, clipboard/search restoration, CSV contents, chart interactions and fetch-failure fallbacks. Nine original historical analytical data and chart files retained their SHA-256 hashes directly on the live site. The updated frozen demo resides at a separate URL from the immutable analytical weekly vintage.

[Documentation index](README.md) lists all ten executed studies, their protocols and supporting evidence. The [repository README](../README.md#rebuild-the-frozen-demo-locally) contains reproduction commands.
