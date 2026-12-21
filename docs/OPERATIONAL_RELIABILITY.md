# Operational reliability — source outages and publication recovery

## Incident and design

On 21 December 2026 the scheduled data run [50851941116](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50851941116) encountered HTTP 403 at the municipal archive and timeouts at both municipal and national WFS endpoints. The successfully retrieved developer resource was committed, but the joint daily marker did not distinguish successful offer collection from failed registry access. The weekly report was available, but its source-health description was incomplete. A missing eligible week would also break the index calendar assertion. The scheduled publication [50879638521](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50879638521) subsequently completed, confirming the default-branch scheduler can execute.

## Independent source state

`main/live_data/source_health.py` stores a durable `market-data/source_health.json` with separate records for catalog, offer batch, municipal RCN archive and national/municipal WFS. Each record includes `status`, `last_attempt`, `last_success` and error class. An exception updates only the failing source, preserves its previous successful timestamp and allows the other checks to execute. The historical joint marker seeds only catalog and WFS states where it provides evidence. Unknown dates remain unknown. The catalog checkpoint advances after successful catalog refresh even if RCN fails. The offer batch can be rerun against the last committed catalog. Failed archive or WFS checks never erase the last available registry records. `last_run.json` retains the overall offer and RCN statuses and the original source statuses for compatibility.

The daily workflow now runs at 07:23 and 16:23 UTC. The second scheduled run retries sources that have no successful check on that UTC date, and processes any pending offer resources. Successful source checks are skipped on the same day. `--force-check` is an explicit manual CLI option. HTTP requests retain their existing retry/backoff settings. GitHub Actions scheduling can be delayed; the stated times are nominal. The run writes resumable checkpoints before signaling a failed or degraded upstream state. A WFS failure with a successful archive is degraded; both registry sources failing is a failure; successful offer collection persists either way. The history audit can still execute if the ingestion step finished and no more batches remain, even if a source-health failure is surfaced by a subsequent step.

## Weekly recovery and service status

The primary publication schedule remains Monday 09:37 UTC. A daily 18:47 UTC recovery/status run selects the latest completed Sunday in Europe/Warsaw. If the analytical vintage is already archived, it skips the expensive rebuild and refreshes the operational status and static site. If it is missing, it attempts the full analysis. Failed preparation or integration steps never commit a partial vintage. The workflow exports only committed `site/` files using `git archive HEAD site`. It computes `service-status.json` from that exported archive, ensuring an incomplete untracked report cannot appear as the latest successful edition. After deploying the preserved public report and status, a failed analytical refresh produces a red workflow conclusion so the failure is visible. An unavailable GitHub runner or deployment failure cannot update the status; browser-side date checks warn about stale status and old editions.

The report renders live source-health warnings separately from its original immutable analytical JSON. The status includes the latest expected reporting Sunday, latest archived Sunday, requested week, publication state, source checks and latest observed source date. Failed or stale RCN checks are visible alongside offer status. Previous report numbers and source/code/model hashes are retained. The first archived HTML received presentation-only corrections, without changing its original `report.json`, source or analytical inputs.

## Missing observations and forecast continuity

`ANALYTICS/market_index.py` now constructs every Sunday from the reference base through the requested cutoff. An empty or entirely ineligible week is explicitly represented in coverage (zero observed or eligible units) and its links are marked insufficient support. A missing link is not a zero change. Following a gap, a supported link starts a new index segment with base 100; changes over 4, 13 or 52 weeks are withheld if they cross segments. The first unsupported week and its immediate successor have unavailable index levels. Normal adjacent links retain the previous calculation. The market outlook reads the current continuous segment only and withholds statistical predictions when that segment has insufficient history. A completely empty current week fails the Stage 1/weekly scoring eligibility gate and therefore keeps the last successful report instead of manufacturing a market observation. As soon as adequate observations return, the historical gap no longer prevents a subsequent report.

## Verification and release policy

The [reliability CI workflow](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/workflows/reliability-tests.yml) runs isolated, non-production tests. The mocked ingestion test invokes the actual `update.main()` with a temporary Parquet fixture and forces both RCN endpoints to time out; the offer catalog and successful offer check remain persisted. A second same-day run restores RCN and checks that the successful catalog refresh was not repeated. Pure-state tests cover separate failure clocks, legacy migration and fallback. Index tests simulate a 1,200-unit market from 30 developers, remove an entire week and verify two unavailable links, a new base, no cross-segment 4-week return and successful next link. The forecast test verifies that AR(1) cannot join the former segment to a recent three-week segment. Archive tests simulate failed publication and verify that the originally published JSON is unchanged, and an uncommitted partial vintage is absent from the exported site. A pinned-data normal-path regression compares all historical published index values to the Stage 4 baseline; the workflow can rebuild the pinned foundation after the original artifact expiry.

Run the tests without touching the actual data branch:

```bash
# main checkout, with live_data requirements installed
python -m unittest discover -s tests -v
# weekly-intelligence checkout, with ANALYTICS requirements installed
python -m unittest discover -s tests -v
```

A true source outage cannot be solved solely by retrying. The pipeline distinguishes availability from last successful data publication and does not infer a recent registry transaction from a successful HTTP response. Existing source licensing, model release decisions, valuation gates and the dated report remain in force.

## Operator runbook

1. Inspect [data ingestion workflow](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/workflows/warsaw-market.yml) and [operational status](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/service-status.json). If a source is failed, check its own last-success timestamp instead of treating all data as failed.
2. The afternoon schedule retries a failed upstream source. If an immediate attempt is warranted, dispatch `warsaw-market.yml` with `mode=daily`. Successful checks of that day are skipped; pending offer parsing remains resumable. No destructive data replacement is required.
3. If the requested Sunday did not publish, dispatch [weekly publication](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/workflows/weekly-publication.yml) with that `as_of`. The archive contains only completed vintages. A rebuild after recovery will publish a missing Sunday; a previously published Sunday remains immutable.
4. Recovery/status runs automatically refresh the current health information. Check both the source-health timestamp and the latest analytical report date before making an operational claim. A stale service-status file is itself shown as a warning.
5. Do not modify a published analytical vintage to hide an outage. A presentation fix may be regenerated from its stored report JSON, with a recorded presentation revision. If GitHub Pages cannot deploy, the last published report remains available until a successful deployment.

## Recorded test evidence — 21 December 2026

| Verification | Result |
| --- | --- |
| [Initial CI 50884233066](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50884233066) | 5 ingestion and 3 analytics/recovery tests passed. |
| [Expanded CI 50884698972](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50884698972) | 9 total tests (5 ingestion, 4 analytics/recovery) and the frozen-data normal-path regression passed. All 67 archived weekly index values matched to relative tolerance 1e-10. |
| [Final CI 50884814753](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50884814753) | Repeated successful 9 tests and normal-path replay; fallback preparation is configured if the original artifact is unavailable. |
| [Real ingestion 50884233043](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50884233043) | Catalog and offer batch `checked`; RCN archive `failed` (HTTPError), WFS `failed` (ConnectTimeout). Commit `411d585` preserves the check states. The last known successful WFS date is 20 December; the archive success timestamp is unknown. The source-failure step correctly failed while retaining developer checkpoint. |
| [Production status deployment 50884457654](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50884457654) | Existing analytical vintage skipped recomputation, committed-site export and health status succeeded, Pages deployment succeeded. |

The actual RCN provider outage is still present. Recovery is confirmed under deterministic simulated failure and recovery, while live source recovery depends on the external endpoint. The deployed workflows continue to retry on schedule. No new analytical date has been artificially generated during these tests.

### Final status deployment

[Run 50885254025](https://github.com/MaciekLad777/Warsaw-Real-Estate-Analysis-and-Price-Prediction/actions/runs/50885254025) completed after the real RCN failure. HTTP 200 on the report and status JSON; catalog and offer batch are `checked`, archive `failed` (HTTPError), WFS `failed` (ConnectTimeout), `latest_published_week=2026-12-20`, `publication_status=archive_preserved`. Git diff confirmed the published `report.json` and `candidates.json` are byte-for-byte unchanged against the earlier archive commit. The updated browser script passes `node --check`.

The full ingestion job ended red as expected because both RCN sources remained unavailable, while the subsequent historical quality audit completed successfully. The public [service status](https://macieklad777.github.io/Warsaw-Real-Estate-Analysis-and-Price-Prediction/service-status.json) exposes both source failures alongside the successful offers checks and the last successful WFS date. The new status UI was validated via HTTP and JavaScript syntax; a fresh interactive browser check could not be completed because the browser automation runtime failed to initialize.
