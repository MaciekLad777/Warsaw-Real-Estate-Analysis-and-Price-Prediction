"""Check the exact market-data checkout used for a new weekly report."""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import duckdb


def check(data, week):
    start = week - timedelta(days=6)
    checks_path = data/'asking/catalog_checks.json'
    checks = json.loads(checks_path.read_text()) if checks_path.exists() else {}
    health = json.loads((data/'source_health.json').read_text())
    problems = []
    for offset in range(7):
        day = str(start + timedelta(days=offset))
        if checks.get(day, '') <= day:
            problems.append(f'No completed catalog scan after {day}')
    for name in ('catalog', 'offer_batch', 'rcn_archive', 'rcn_wfs'):
        state = health[name]
        if state['status'] != 'checked' or str(state.get('last_success'))[:10] < str(week):
            problems.append(f'{name}: failed or stale')
    with duckdb.connect() as db:
        db.read_parquet(str(data/'asking/catalog.parquet')).create_view('catalog')
        db.read_parquet(str(data/'asking/resources/*.parquet'), filename=True).create_view('attempts')
        db.read_parquet(str(data/'asking/content/*.parquet')).create_view('content')
        missing = db.execute("""
            WITH latest AS (
                SELECT * FROM attempts
                QUALIFY row_number() OVER (PARTITION BY resource_id ORDER BY attempt DESC, filename DESC) = 1
            ), prices AS (
                SELECT dataset_id, source_sha256, count(*) AS stored
                FROM content GROUP BY dataset_id, source_sha256
            )
            SELECT c.resource_id, coalesce(l.status, 'unattempted')
            FROM catalog c LEFT JOIN latest l USING(resource_id)
            LEFT JOIN prices p ON p.dataset_id=l.dataset_id AND p.source_sha256=l.sha256
            WHERE try_cast(c.date AS DATE) BETWEEN ? AND ?
            AND (l.status IS DISTINCT FROM 'parsed' OR l.date IS DISTINCT FROM c.date
                OR l.dataset_id IS DISTINCT FROM c.dataset_id OR l.sha256 IS NULL
                OR (l.warsaw_rows > 0 AND coalesce(p.stored, 0) = 0))
        """, [start, week]).fetchall()
        problems.extend(f'{key}: {status} or inconsistent content' for key, status in missing)
        if not db.execute("SELECT count(*) FROM catalog WHERE try_cast(date AS DATE) BETWEEN ? AND ?", [start, week]).fetchone()[0]:
            problems.append('Empty weekly catalog')
    return problems


if __name__ == '__main__':
    issues = check(Path(sys.argv[1]), date.fromisoformat(sys.argv[2]))
    if issues:
        sys.exit(f'Publication blocked ({len(issues)} issues): ' + '; '.join(issues[:20]))
    print('Weekly catalog, resource ledger, price content and source health checked.')
