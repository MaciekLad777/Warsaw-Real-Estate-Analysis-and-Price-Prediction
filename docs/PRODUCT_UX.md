# Buyer-facing report and product experience

**Design release — 21 December 2026.**

- [Live weekly report](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/)
- [Interactive product demonstration, frozen week 20 December 2026](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/demo/2026-12-20/)
- [Publication archive](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/archive.html)

The product serves buyers and individual investors comparing developer apartments in Warsaw. It turns a recurring analytical report into a sequence of decisions: assess market activity, enter a budget and size range, inspect comparable offers, understand valuation uncertainty, choose apartments to investigate, and retain a reproducible shortlist.

## Design choices

| Research evidence | Buyer interaction and value |
|---|---|
| Matched-unit weekly index and source support | A compact weekly snapshot with actual movement, raw median, matched count, source coverage and current availability notices. |
| Independent local asking-price reference and transaction valuation | Distinct comparison modes with transparent entry criteria and eligible counts. The local value shortlist requires both the local-price and model-point checks; market-cost context remains accessible. |
| Empirical uncertainty and original price-list observations | Each card shows asking total and PLN/m², modeled point, lower/upper 80% interval, relative gaps, support and an explicit source/availability note. A shared within-card scale places the observed ask and estimate on the actual historical interval. |
| Buyer budget and preferences | Immediate district/budget/area filters, sorting, optional diversification, a sample search, resumable shareable URL and an export of all filtered records. |
| Alternative apartment choices | Select up to three observations across comparison views. Compare asking prices, area, point estimate, ranges, local reference, recent change and source links side by side. Unit suffixes make near-identical profiles distinguishable. |
| Asking and deed market series | Interactive date-range controls and series toggles, keyboard/hover/touch inspection, source-based chart plotting, and retained static image fallback. Same-unit and mixed-stock price indices are separately labeled; transaction registry maturity is prominent. |
| Geographic heterogeneity, model quality and research-only forecasts | Sort districts by asking median, stock or weekly change and open the same district in the finder. Historical validation, forward monitoring, coverage and exact analysis provenance are available in evidence sections. Experimental predictions remain out of the public consumer view. |

The visual system is deliberately restrained: deep teal navigation, light sage hierarchy, neutral typography, consistent card/line/grid styling and amber source/uncertainty signals. Charts represent the actual index series and are served from each dated edition's CSV. There are no decorative stock images or external runtime dependencies. The responsive layout shifts to single-column apartment cards, horizontally scrollable comparison tables and narrower chart labels on smaller screens. Native controls, focus styling, keyboard chart browsing, a skip link, status regions and reduced-motion handling support keyboard and mobile access.

## A walkthrough grounded in the frozen data

The complete snapshot contains 15,233 observed developer units. 12,957 pass source/valuation eligibility, 10,946 have supported independent local asking references, and **62** clear the local + valuation criteria; **zero** clear the conservative interval threshold. All seven diversified candidates are shown in the initial local-value view.

Choose the built-in PLN 800,000 budget, 40–80 m² example. The exact frozen data yield **27 matching observations and seven diversified alternatives**. The user can turn off diversification, sort by total cost, compare selected properties (up to three), share their search settings in a link, or download the full 27-row result. The sample is useful for showing a realistic business workflow without overstating the evidence.

For example, the comparison screenshot uses two genuinely observed developer records, including a Białołęka unit asking PLN 503,650, approximately 50.4 m² and PLN 9,999/m², and a Włochy unit asking PLN 661,521, approximately 55.6 m² and PLN 11,900/m². Their local and transaction-based estimates differ, so the interface displays both references, the historical range and source verification. These are comparison cases; availability and final price terms require developer confirmation.

![Desktop overview](evidence/product_ux/desktop-overview.png)

![Buyer finder](evidence/product_ux/desktop-finder.png)

![Side-by-side comparison](evidence/product_ux/desktop-comparison.png)

![Market chart controls](evidence/product_ux/desktop-market.png)

![Responsive mobile offer card](evidence/product_ux/mobile-offer.png)

## Commercial proposition

The public report demonstrates a recurring value proposition: consolidate many developer price lists, place individual asking prices in their geographic and transaction context, and reduce the effort required to identify and prioritize inspections and price discussions. The product could support a free city-level market briefing and a subscription to buyer-specific saved watchlists, scheduled alerts or comparison briefings. This is a commercial hypothesis. The demo implements searching, comparing, shareable filters and exports; payments, accounts and automated customer messaging are future concepts. Willingness to pay and time saved need user trials and measurement.

## Release and data provenance

The original 20 December report retains its source revision, analysis JSON, candidate JSON, charts and index CSV files. Its presentation is refreshed with the same renderer and explicitly identifies the legacy district/area asking reference. The separate product demo uses the same frozen source revision 399ae1ed70a42d4d851a9fcbce94971aee2c3bfe, re-evaluated by the later validated local-peer and monitoring pipeline. It is labeled a frozen demonstration at its own URL and excluded from the automated weekly publication history. Both presentation revisions record analysis provenance and canonical LF text SHA-256 hashes, independent of Windows worktree newline conversion. Subsequent weekly reports use the new renderer and the current data; the schedule, publication-date semantics and release gates are retained.

The [normal report builder](../ANALYTICS/weekly_report.py) uses the [presentation renderer](../ANALYTICS/report_presentation.py) to copy the [template](../REPORTS/weekly.html), CSS and JavaScript into each publication vintage. The renderer can also regenerate a presentation from immutable report JSON. The root archive indexes only actual dated reports and links separately to the frozen product demo.

## Acceptance checks

Two renderer unit tests verify analysis JSON preservation, script escaping, static assets and separate archive/demo routes. The [browser test](../tests/report_browser_check.py) checks actual frozen data on desktop and narrow mobile viewports:

- Correct 62 concordant observations and seven diversified initial results; legacy archive separately retains 2,093 district comparisons.
- Independent budget and area filtering; the sample returns 27 rows, seven diversified; exact export row equivalence against source JSON.
- Input error and strict empty states; mode switching; sorting and expand results; three-property comparison limit and clear.
- Copied shareable link and restored query settings; district-to-finder navigation.
- Chart period and series selection, keyboard inspection of exact dates, fallback if a CSV cannot be retrieved.
- No page-level horizontal overflow at 390px and 320px widths, with scrollable wide tables; static archive links and candidate fetch failure.

[Local browser verification details](evidence/product_ux/ui-validation.json) record the actual counts and coverage. Desktop and mobile screenshots were captured from the deployed site in headless Microsoft Edge with the frozen product analysis. The [cloud acceptance workflow 50913762211](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50913762211) rebuilt the normal weekly edition from the pinned foundation, checked all nine historical data/chart assets for byte-for-byte preservation, and passed the independent Chromium browser checks. The final presentation assets were also rerendered from the cloud-tested demo and archived original, then passed the extended local Edge checks including clipboard, three-unit selection cap and 320px layout. The user-facing demonstration remains English for an international portfolio audience.

The [production GitHub Pages deployment 50914593398](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50914593398) completed successfully. Live HTTP checks returned 200 for the historical report, frozen demo, archive, candidate JSON and JavaScript assets. All nine previously published analytical JSON, CSV and chart files matched their original SHA-256 hashes directly from the live URL. The full browser acceptance suite passed again against the actual deployed website, including copied search links, exact 27-record CSV, three-unit limit, period selection and mobile layout.
