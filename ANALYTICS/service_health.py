"""Publish operational status without modifying any analytical vintage."""
import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


def latest_completed_sunday(now):
    day = now.astimezone(ZoneInfo('Europe/Warsaw')).date()
    return day - timedelta(days=(day.weekday()+1 if day.weekday()!=6 else 7))


def operational_status(site, source_dir, requested, outcome, now=None):
    now = now or datetime.now(timezone.utc)
    versions = sorted(p.parent.name for p in (site/'weeks').glob('*/report.json'))
    source_file = source_dir/'source_health.json'
    source = json.loads(source_file.read_text(encoding='utf8')) if source_file.exists() else {}
    run_file = source_dir/'last_run.json'
    run = json.loads(run_file.read_text(encoding='utf8')) if run_file.exists() else {}
    names = {'catalog':'catalog_status','offer_batch':'offers_status','rcn_archive':'archive_status','rcn_wfs':'wfs_status'}
    for key, legacy in names.items():
        if key not in source:
            source[key] = {'status':run.get(legacy,'unknown'),'last_success':None,'last_attempt':None}
    return {'checked_at_utc':now.isoformat(),'requested_week':requested,'expected_week':str(latest_completed_sunday(now)),
            'latest_published_week':versions[-1] if versions else None,'publication_status':outcome,
            'sources':source,'latest_source_observation':run.get('last_observed')}


def main():
    p=argparse.ArgumentParser(); p.add_argument('--site',type=Path,required=True); p.add_argument('--source-dir',type=Path,required=True); p.add_argument('--requested',required=True); p.add_argument('--outcome',required=True,choices=['published','archive_preserved','build_failed']); a=p.parse_args()
    status=operational_status(a.site,a.source_dir,a.requested,a.outcome)
    path=a.site/'service-status.json'; temporary=path.with_suffix('.tmp'); temporary.write_text(json.dumps(status,indent=2),encoding='utf8'); temporary.replace(path)
    print(json.dumps(status,indent=2))

if __name__=='__main__': main()
