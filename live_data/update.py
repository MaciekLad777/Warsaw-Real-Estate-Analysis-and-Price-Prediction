"""Incremental Warsaw market ingestion. The data branch is the durable checkpoint."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit, unquote, urlencode

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from parse_primary import read, normalize
from parse_rcn import parse_archive
from wfs_rcn import update_wfs
from source_health import atomic_json, load_health, due, check, report_status

API = 'https://api.dane.gov.pl'
RCN_PAGE = 'https://architektura.um.warszawa.pl/udostepniane-dane-rcn1'
LOCAL = threading.local()


def session():
    s = requests.Session()
    s.mount('https://', HTTPAdapter(max_retries=Retry(total=2, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])))
    s.headers['User-Agent'] = 'WarsawMarketMonitor/1.0 (public data research)'
    return s


def get(url):
    if not hasattr(LOCAL, 'session'):
        LOCAL.session = session()
    destination, options = source_target(url)
    response = LOCAL.session.get(destination, timeout=(15, 60 if options else 45), **options)
    response.raise_for_status()
    return response.content


def source_target(url):
    relay_url = os.environ.get('DANE_GOV_RELAY_URL')
    relay_token = os.environ.get('DANE_GOV_RELAY_TOKEN')
    original = urlsplit(url)
    if relay_url and relay_token and original.scheme == 'https' and original.netloc in ('api.dane.gov.pl', 'architektura.um.warszawa.pl'):
        relay = urlsplit(relay_url)
        if relay.scheme != 'https' or not relay.netloc or relay.username or relay.password:
            raise RuntimeError('Invalid public catalog relay URL')
        destination = urlunsplit((relay.scheme, relay.netloc, original.path, original.query, ''))
        return destination, {'headers': {'Authorization': f'Bearer {relay_token}'}}
    return url, {}




def pages(url):
    while url:
        page = json.loads(get(url))
        yield page
        url = page.get('links', {}).get('next')
        time.sleep(0.25)


def catalog_day_pages(day):
    for attempt in range(1, 4):
        try:
            return scan_catalog_day(day)
        except RuntimeError as exc:
            if attempt == 3:
                raise
            print(f'Catalog scan {attempt} failed: {exc}; retrying {day}', flush=True)
            time.sleep(2 * attempt)


def scan_catalog_day(day):
    # Explicit pagination remains complete even when the API omits next links.
    next_day = day + timedelta(days=1)
    params = {'created[gte]': day.isoformat(), 'created[lt]': next_day.isoformat(), 'sort': 'id', 'per_page': 100}
    count = None
    initial_count = None
    seen = set()
    number = 1
    result = []
    while count is None or len(seen) < count:
        params['page'] = number
        page = json.loads(get(f'{API}/resources?{urlencode(params)}'))
        reported = page['meta']['count']
        if count is None:
            initial_count = reported
        elif reported < count:
            raise RuntimeError(f'Catalog shrank for {day} on page {number}: {count} -> {reported}')
        count = reported
        ids = {item['id'] for item in page['data']}
        if (not ids and len(seen) < count) or seen.intersection(ids):
            raise RuntimeError(f'Incomplete catalog pagination for {day}: {len(seen)}/{count} resources')
        seen.update(ids)
        result.append(page)
        number += 1
        time.sleep(0.25)
    if len(seen) != count:
        raise RuntimeError(f'Catalog changed during pagination for {day}')
    if count != initial_count:
        # IDs are sorted ascending. New IDs can extend a day while it is scanned.
        # Verify the final count and the first page before accepting the extended scan.
        params['page'] = 1
        first = json.loads(get(f'{API}/resources?{urlencode(params)}'))
        if first['meta']['count'] != count or [r['id'] for r in first['data']] != [r['id'] for r in result[0]['data']]:
            raise RuntimeError(f'Catalog still changing for {day} after {count} records')
    print(f'Catalog date {day}: {len(seen)} resources (initial count {initial_count})', flush=True)
    return result


def recent_catalog_pages(since, through):
    # Independent calendar-day windows can be retrieved concurrently without
    # increasing the number of requests. Each day retains its completeness check.
    days = [since + timedelta(days=offset) for offset in range((through-since).days+1)]
    if not days:
        return
    with ThreadPoolExecutor(max_workers=min(3, len(days))) as pool:
        for offset in range(0, len(days), 3):
            for day_pages in pool.map(catalog_day_pages, days[offset:offset+3]):
                yield from day_pages


def resource(item, dataset_id=None):
    a = item['attributes']
    relationship = item.get('relationships', {}).get('dataset', {}).get('data') or {}
    dataset_id = dataset_id or relationship.get('id') or a.get('dataset_id')
    if not dataset_id:
        return None
    return dict(dataset_id=str(dataset_id), resource_id=str(item['id']), date=a.get('data_date') or (a.get('created') or '')[:10], date_field='data_date' if a.get('data_date') else 'created', format=a.get('format'), title=a.get('title'), file_size=a.get('file_size'), url=a.get('file_url') or a.get('download_url') or a.get('link'), download_url=a.get('download_url'), link=a.get('link'))


def refresh_catalog(catalog, data):
    # New national price-list resources are inspected by actual investment city.
    # Expand all historical resources for newly confirmed Warsaw datasets.
    known = set(catalog.dataset_id)
    expanded_path = data/'asking/expanded_datasets.json'
    if expanded_path.exists():
        expanded = set(json.loads(expanded_path.read_text(encoding='utf-8')))
    else:
        expanded = set(pd.read_parquet(data/'asking/resources/seed.parquet').dataset_id.astype(str))
    confirmed = set()
    for path in (data/'asking/resources').glob('*.parquet'):
        record = pd.read_parquet(path, columns=['dataset_id', 'warsaw_rows'])
        confirmed.update(record.loc[record.warsaw_rows.gt(0),'dataset_id'].astype(str))
    today = datetime.now(timezone.utc).date()
    since_date = today - timedelta(days=4)
    marker = data/'last_daily_check.json'
    if marker.exists():
        last_success = date.fromisoformat(json.loads(marker.read_text(encoding='utf-8'))['date'])
        since_date = min(since_date, last_success - timedelta(days=2))
    found = []
    for page in recent_catalog_pages(since_date, today):
        for item in page['data']:
            r = resource(item)
            regions = item['attributes'].get('regions') or []
            in_warsaw = any('warszaw' in str(region.get('name', '')).lower() for region in regions)
            if r and (r['dataset_id'] in known or ((in_warsaw or not regions) and re.search(r'cen[ay]|cennik|deweloper|mieszka|inwestyc|nieruchomo', str(r['title']), re.I))):
                found.append(r)
    for source in sorted(confirmed - expanded):
        for page in pages(f'{API}/datasets/{source}/resources?per_page=100&sort=-data_date'):
            found.extend(r for item in page['data'] if (r := resource(item,source)))
        expanded.add(source)
    expanded_path.write_text(json.dumps(sorted(expanded)),encoding='utf-8')
    if found:
        catalog = pd.concat([catalog, pd.DataFrame(found)], ignore_index=True).drop_duplicates('resource_id', keep='last')
    print(f'Catalog refresh: {len(found)} candidate resources', flush=True)
    return catalog, since_date, today


def record_catalog_checks(data, since_date, today):
    coverage = data/'asking/catalog_checks.json'
    checks = json.loads(coverage.read_text()) if coverage.exists() else {}
    for offset in range((today - since_date).days + 1):
        day = since_date + timedelta(days=offset)
        if day < today:
            checks[day.isoformat()] = today.isoformat()
    atomic_json(coverage, checks)


def fetch(r):
    result = {k: r[k] for k in ('dataset_id', 'resource_id', 'date')}
    result.update(sha256=None, status='failed', source_rows=0, warsaw_rows=0, attempt=int(r['attempt']))
    failures = []
    visited = set()
    for field in ('url', 'download_url', 'link'):
        url = r.get(field)
        if url in visited:
            continue
        visited.add(url)
        if isinstance(url, str) and url.startswith(('https://', 'http://')):
            try:
                body = get(url)
                if body:
                    sha = hashlib.sha256(body).hexdigest()
                    result['sha256'] = sha
                    return result, body
                failures.append(f'{field}: empty response')
            except (requests.RequestException, ValueError) as exc:
                status = exc.response.status_code if getattr(exc, 'response', None) is not None else None
                failures.append(f'{field}: HTTP {status}' if status else f'{field}: {type(exc).__name__}')
    result['reason'] = '; '.join(failures) or 'No usable URL'
    return result, None


def process_batch(data, catalog, count, run_id, retry_parse_ids=()):
    ledgers = sorted((data/'asking/resources').glob('*.parquet'))
    ledger = pd.concat([pd.read_parquet(f).assign(batch=f.stem) for f in ledgers], ignore_index=True)
    ledger['resource_id'] = ledger.resource_id.astype(str)
    ledger['dataset_id'] = ledger.dataset_id.astype(str)
    ledger = ledger.sort_values('attempt').drop_duplicates('resource_id', keep='last')
    # Content is only stored once per source and SHA; failed files remain retryable.
    parsed = ledger[ledger.status.isin(['parsed', 'unsupported']) & ledger.sha256.notna()]
    seen = {(r.dataset_id, r.sha256): (r.status, r.source_rows, r.warsaw_rows) for r in parsed.itertuples()}
    merged = catalog.merge(ledger[['resource_id','status','attempt','batch']], on='resource_id', how='left')
    retry = merged.status.isin(['failed','error']) & merged.attempt.lt(3)
    today = date.fromisoformat(f'{run_id[:4]}-{run_id[4:6]}-{run_id[6:8]}')
    last = pd.to_datetime(merged.batch.str[:8], format='%Y%m%d', errors='coerce')
    age = (pd.Timestamp(today) - last).dt.days
    recent = merged.date.ge(str(today - timedelta(days=14)))
    delayed = merged.status.eq('failed') & merged.attempt.ge(3) & (age.ge(7) | (recent & age.ge(1)) | last.isna())
    retry |= delayed
    retry |= merged.status.isin(['error','failed']) & merged.resource_id.isin(retry_parse_ids)
    candidates = merged[merged.status.isna() | retry].copy()
    if retry_parse_ids:
        candidates = candidates[candidates.resource_id.isin(retry_parse_ids) & candidates.status.isin(['error','failed'])]
        count = len(candidates)
    candidates['attempt'] = candidates.attempt.fillna(0).astype(int) + 1
    candidates = candidates.sort_values(['date','resource_id'], ascending=False)
    # Keep historical retries bounded and give new resources priority.
    deferred = candidates[delayed.reindex(candidates.index)]
    deferred = deferred.assign(recent=recent.loc[deferred.index])
    deferred = deferred.sort_values(['recent', 'batch'], ascending=[False, True])
    if retry_parse_ids:
        batch = candidates
    else:
        batch = pd.concat([candidates.drop(deferred.index), deferred.head(20)]).head(count)
    print(f'Processing {len(batch)} of {len(candidates)} pending resources', flush=True)
    records, values = [], []
    with ThreadPoolExecutor(max_workers=10) as pool:
        for i, (result, body) in enumerate(pool.map(fetch, batch.to_dict('records')), 1):
            key = (result['dataset_id'], result['sha256'])
            if body is not None:
                if key in seen:
                    result['status'], result['source_rows'], result['warsaw_rows'] = seen[key]
                else:
                    try:
                        frames = read(body)
                        rows = []
                        for frame in frames:
                            normalized, _ = normalize(frame, result)
                            rows.extend(normalized)
                        result.update(status='parsed' if frames else 'unsupported', source_rows=sum(len(f) for f in frames), warsaw_rows=len(rows))
                        if rows:
                            frame = pd.DataFrame(rows).drop(columns=['resource_id','snapshot_date'])
                            frame['developer_key'] = frame.pop('developer_tax_id').map(lambda x: hashlib.sha256(str(x).encode()).hexdigest() if pd.notna(x) else None)
                            values.append(frame.drop_duplicates())
                        seen[key] = (result['status'], result['source_rows'], result['warsaw_rows'])
                    except Exception as exc:
                        result['status'] = 'error'
                        result['reason'] = type(exc).__name__
                        print(f"Parse failed for {result['resource_id']}: {type(exc).__name__}", flush=True)
            records.append(result)
            if i % 250 == 0:
                print(f'{i}/{len(batch)} processed', flush=True)
    errors = [{k: r[k] for k in ('resource_id','dataset_id','attempt','status','reason')} for r in records if 'reason' in r]
    if errors:
        folder = data/'asking/errors'
        folder.mkdir(exist_ok=True)
        atomic_json(folder/f'{run_id}.json', errors)
    if records:
        schema = pq.read_schema(data/'asking/resources/seed.parquet')
        pq.write_table(pa.Table.from_pandas(pd.DataFrame(records), schema=schema, preserve_index=False), data/f'asking/resources/{run_id}.parquet')
    if values:
        # Enforce the seeded schema, including columns that happen to be all null.
        schema = pq.read_schema(data/'asking/content/seed.parquet')
        result = pd.concat(values, ignore_index=True).reindex(columns=schema.names)
        pq.write_table(pa.Table.from_pandas(result, schema=schema, preserve_index=False), data/f'asking/content/{run_id}.parquet')
    print(pd.Series([r['status'] for r in records]).value_counts().to_dict(), flush=True)
    for error in errors:
        print(f"Resource {error['resource_id']} attempt {error['attempt']}: {error['reason']}", flush=True)
    return len(candidates) - len(deferred) > len(batch) or any(r['status'] in ('failed','error') and r['attempt'] < 3 for r in records)


def enrich_rcn(target, data):
    from parse_primary import district
    frame = pd.read_parquet(target)
    features = json.loads((Path(__file__).parent/'warsaw_districts_prg.geojson').read_text(encoding='utf-8'))['features']
    codes = {f['properties']['kod'][:6]: f['properties']['nazwaJednostki'].removesuffix(' - dzielnica') for f in features}
    frame['district'] = frame.cadastral_id.str[:6].map(codes)
    frame['district_source'] = frame.district.notna().map({True:'TERYT', False:'unknown'})
    missing = frame.district.isna() & frame.longitude.notna() & frame.latitude.notna()
    frame.loc[missing, 'district'] = [district(lon,lat) for lon,lat in zip(frame.loc[missing,'longitude'],frame.loc[missing,'latitude'])]
    frame.loc[missing & frame.district.notna(),'district_source'] = 'PRG geometry'
    old = pd.concat([pd.read_parquet(f,columns=['street','building','district']) for f in (data/'rcn').glob('*.parquet')],ignore_index=True)
    address = pd.concat([old,frame[['street','building','district']]]).dropna().groupby(['street','building']).district.agg(['first','nunique'])
    address = address[address['nunique']==1]['first']
    missing = frame.district.isna()
    resolved = frame.loc[missing,['street','building']].merge(address.rename('resolved'),on=['street','building'],how='left')
    resolved.index = frame.index[missing]
    matched = resolved.resolved.notna()
    frame.loc[resolved.index[matched],'district'] = resolved.loc[matched,'resolved']
    frame.loc[resolved.index[matched],'district_source'] = 'same address'
    dt = pd.to_datetime(frame.deed_date,errors='coerce')
    frame['valid_date'] = dt.between('2006-01-01',str(date.today()))
    frame['year'] = dt.dt.year
    frame['month'] = dt.dt.to_period('M').astype(str)
    frame['price_per_m2'] = frame.price_pln/frame.area_m2
    frame['usable_basic'] = frame.valid_date & frame.market.isin(['primary','secondary']) & frame.price_pln.gt(0) & frame.area_m2.gt(0)
    frame['candidate_standard_sale'] = frame.usable_basic & frame.deal_type.isin(['','1']) & frame.share.isin(['','1/1']) & frame.price_per_m2.between(500,100000) & frame.area_m2.between(10,500)
    frame = frame.drop_duplicates(['transaction_id','property_id','unit_id'])
    schema = pq.read_schema(data/'rcn/2026.parquet')
    pq.write_table(pa.Table.from_pandas(frame, schema=schema, preserve_index=False), target)


def archive_links(html):
    class LinkParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.links = []

        def handle_starttag(self, tag, attrs):
            if tag == 'a':
                href = dict(attrs).get('href')
                if href:
                    self.links.append(urljoin(RCN_PAGE, href))

    parser = LinkParser()
    parser.feed(html)
    selected = {}
    for url in parser.links:
        path = unquote(urlsplit(url).path)
        match = re.search(r'rciwn_(\d{4})(?:_(\d{8}|\d{4}))?_wynik\.zip(?:/|$)', path, re.I)
        if not match:
            continue
        year, suffix = match.groups()
        period, revision = year, ''
        if suffix and len(suffix) == 4:
            period = f'{year}-{suffix}'
        elif suffix:
            revision = date.fromisoformat(f'{suffix[:4]}-{suffix[4:6]}-{suffix[6:]}').isoformat()
        if period not in selected or revision > selected[period][0]:
            selected[period] = (revision, url)
    if not selected:
        title = re.search(r'<title[^>]*>(.*?)</title>', html, re.I | re.S)
        raise RuntimeError(f'No recognized RCN archive links found (HTML length={len(html)}, links={len(parser.links)}, title={title.group(1).strip()[:100] if title else "unknown"})')
    return {period: url for period, (_, url) in selected.items()}


def update_rcn(data):
    manifest_path = data/'rcn/manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    html = get(RCN_PAGE).decode('utf-8', errors='replace')
    links = archive_links(html)
    if manifest and max(row['name'] for row in manifest) not in links:
        raise RuntimeError('Latest known RCN archive missing from source page')
    print(f'RCN archive periods: {sorted(links)}', flush=True)
    for name, url in links.items():
        prior = next((r for r in manifest if r['name']==name), None)
        destination, options = source_target(url)
        with session() as s:
            header = s.head(destination, **options, timeout=(15,60), allow_redirects=True)
            header.raise_for_status()
        modified = header.headers.get('Last-Modified')
        length = header.headers.get('Content-Length')
        etag = header.headers.get('ETag')
        if prior and prior['url']==url and (not length or int(length)==prior['bytes']) and (not prior.get('last_modified') or modified==prior['last_modified']) and (not prior.get('etag') or etag==prior['etag']):
            prior.update(last_modified=modified,etag=etag)
            continue
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp)/f'{name}.zip'
            with session() as s, s.get(destination, **options, stream=True, timeout=(20,180)) as response:
                response.raise_for_status()
                with archive.open('wb') as out:
                    for block in response.iter_content(chunk_size=1024*1024): out.write(block)
            with archive.open('rb') as f: digest = hashlib.file_digest(f,'sha256').hexdigest()
            if not prior or digest != prior['sha256']:
                target = Path(temp)/f'{name}.parquet'
                report = parse_archive(archive, target)
                if not report['linked_rows']:
                    raise RuntimeError(f'Empty RCN archive: {name}')
                enrich_rcn(target, data)
                target.replace(data/f'rcn/{name}.parquet')
            manifest = [r for r in manifest if r['name']!=name]
            manifest.append(dict(name=name,url=url,bytes=archive.stat().st_size,sha256=digest,last_modified=modified,etag=etag))
            manifest_path.write_text(json.dumps(sorted(manifest,key=lambda x:x['name']),indent=2),encoding='utf-8')
    manifest_path.write_text(json.dumps(sorted(manifest,key=lambda x:x['name']),indent=2),encoding='utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--mode', choices=['daily','backfill','archive'], required=True)
    parser.add_argument('--batch-size', type=int, default=2500)
    parser.add_argument('--force-check', action='store_true', help='Repeat successful source checks today')
    parser.add_argument('--ovh-export', type=Path, help='Prefer the independent OVH transaction checkpoint')
    parser.add_argument('--retry-parse', nargs='+', default=[], help='Reprocess selected failed downloads or parse errors after a parser fix')
    args = parser.parse_args()
    data = args.data.resolve()
    if args.mode == 'archive':
        health = load_health(data)
        ok, _ = check(health, 'rcn_archive', lambda: update_rcn(data))
        atomic_json(data/'source_health.json', health)
        status = json.loads((data/'last_run.json').read_text(encoding='utf-8'))
        status['archive_status'] = health['rcn_archive']['status']
        status['rcn_status'] = report_status(health)[1]
        atomic_json(data/'last_run.json', status)
        if os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
                print('archive_ok=' + str(ok).lower(), file=out)
        return
    catalog_path = data/'asking/catalog.parquet'
    catalog = pd.read_parquet(catalog_path)
    # Align previously committed partitions to the seed schema (all-null columns
    # in an early batch must remain typed for dataset-wide Parquet readers).
    content_dir = data/'asking/content'
    schema = pq.read_schema(content_dir/'seed.parquet')
    for path in content_dir.glob('*.parquet'):
        if not pq.read_schema(path).equals(schema, check_metadata=False):
            pq.write_table(pq.read_table(path).cast(schema), path)
    daily_marker = data/'last_daily_check.json'
    today = str(datetime.now(timezone.utc).date())
    health = load_health(data)
    if not args.retry_parse and due(health, 'catalog', today, args.force_check):
        def refresh_and_save():
            refreshed, since_date, through = refresh_catalog(catalog, data)
            temporary = catalog_path.with_suffix('.tmp')
            refreshed.to_parquet(temporary, index=False)
            temporary.replace(catalog_path)
            record_catalog_checks(data, since_date, through)
            return refreshed
        ok, refreshed = check(health, 'catalog', refresh_and_save)
        if ok:
            catalog = refreshed
            atomic_json(daily_marker, {'date': today, 'catalog': 'checked', 'rcn': health['rcn_wfs']['status']})
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')
    batch_ok, pending = check(health, 'offer_batch', lambda: process_batch(data, catalog, args.batch_size, run_id, args.retry_parse))
    more = bool(pending) if batch_ok else False
    if not args.retry_parse and due(health, 'rcn_archive', today, args.force_check):
        check(health, 'rcn_archive', lambda: update_rcn(data))
    if not args.retry_parse and (args.ovh_export is not None or due(health, 'rcn_wfs', today, args.force_check)):
        imported = False
        if args.ovh_export is not None:
            from ovh_rcn import import_checkpoint
            imported, worker_health = check(health, 'rcn_wfs', lambda: import_checkpoint(data, args.ovh_export))
            if imported:
                health['rcn_wfs'].update(last_attempt=worker_health['last_attempt'], last_success=worker_health['last_success'])
        if not imported:
            check(health, 'rcn_wfs', lambda: update_wfs(data, get))
    atomic_json(data/'source_health.json', health)
    catalog_status = health['catalog']['status']
    archive_status = health['rcn_archive']['status']
    wfs_status = health['rcn_wfs']['status']
    offers_status, rcn_status = report_status(health)
    ledger = pd.concat([pd.read_parquet(f) for f in (data/'asking/resources').glob('*.parquet')],ignore_index=True)
    ledger = ledger.sort_values('attempt').drop_duplicates('resource_id',keep='last')
    warsaw = ledger[ledger.warsaw_rows.gt(0)]
    dated = warsaw[warsaw.date.le(today)]
    status = dict(run_id=run_id, mode=args.mode, catalog_resources=len(catalog), attempted_resources=len(ledger), unattempted_resources=int((~catalog.resource_id.isin(ledger.resource_id)).sum()), status_counts=ledger.status.value_counts().to_dict(), warsaw_resources=len(warsaw), warsaw_datasets=int(warsaw.dataset_id.nunique()), first_observed=str(dated.date.min()), last_observed=str(dated.date.max()), future_dated_resources=int(warsaw.date.gt(today).sum()), more=bool(more), offers_status=offers_status, rcn_status=rcn_status, archive_status=archive_status, wfs_status=wfs_status, catalog_status=catalog_status)
    atomic_json(data/'last_run.json', status)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a') as out: print(f'more={str(bool(more)).lower()}',file=out); print(f'rcn_status={rcn_status}',file=out); print(f'catalog_status={catalog_status}',file=out); print(f'offers_status={offers_status}',file=out)


if __name__ == '__main__':
    main()
