"""Incremental official Warsaw RCN WFS changes, keyed against the city archive."""
import hashlib
import json
import shutil
import time
from xml.etree import ElementTree as ET
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlencode

import pandas as pd

URL = 'https://wms2.um.warszawa.pl/geoserver/rcn/wfs'
NATIONAL = 'https://mapy.geoportal.gov.pl/wss/service/rcn'
FIELDS = 'SHAPE,LOK_ID_LOKALU,LOK_LICZBA_IZB,LOK_NR_KOND,LOK_POW_UZYT,LOK_CENA_BRUTTO,NIER_RODZAJ,NIER_PRAWO,NIER_UDZIAL,NIER_CENA_BRUTTO,TRAN_LOKALNY_ID_IIP,TRAN_WERSJA_ID,TRAN_RODZAJ_TRANS,TRAN_RODZAJ_RYNKU,TRAN_CENA_BRUTTO,DOK_DATA,LOK_ADRES,TERYT'


def city_pages(since, get):
    params = dict(service='WFS', version='2.0.0', request='GetFeature', typeNames='rcn:lokale', count=500, outputFormat='application/json', srsName='EPSG:4326', CQL_FILTER=f"LOK_FUNKCJA = 'mieszkalna' AND TRAN_WERSJA_ID >= '{since}T00:00:00'", sortBy='TRAN_WERSJA_ID A,TRAN_LOKALNY_ID_IIP A,LOK_ID_LOKALU A', propertyName=FIELDS)
    results = []
    expected = None
    while True:
        params['startIndex'] = len(results)
        page = json.loads(get(URL+'?'+urlencode(params)))
        if page.get('type') != 'FeatureCollection':
            raise RuntimeError('Invalid municipal RCN WFS response')
        if expected is None:
            expected = int(page['numberMatched'])
        batch = page['features']
        if not batch and len(results) < expected:
            raise RuntimeError('Premature end of RCN WFS pagination')
        results.extend(batch)
        if len(results) >= expected:
            return results


def national_xml(params, get):
    for attempt in range(5):
        try:
            xml = ET.fromstring(get(NATIONAL+'?'+urlencode(params)))
            if xml.tag.endswith('FeatureCollection'):
                return xml
        except ET.ParseError:
            pass
        if attempt < 4:
            time.sleep(2**attempt)
    raise RuntimeError('National Geoportal did not return a WFS FeatureCollection')


def national_latest(get):
    region = '<fes:Filter xmlns:fes="http://www.opengis.net/fes/2.0"><fes:PropertyIsEqualTo><fes:ValueReference>TERYT</fes:ValueReference><fes:Literal>1465</fes:Literal></fes:PropertyIsEqualTo></fes:Filter>'
    params = dict(SERVICE='WFS',REQUEST='GetFeature',VERSION='2.0.0',TYPENAMES='ms:lokale',COUNT=1,FILTER=region,SORTBY='TRAN_WERSJA_ID D',PROPERTYNAME='TRAN_WERSJA_ID')
    return national_xml(params,get).findtext('.//{*}TRAN_WERSJA_ID/{*}timePosition')


def national_pages(since, get):
    from pyproj import Transformer
    transformer = Transformer.from_crs(2180,4326,always_xy=True)
    equal = lambda name, value: f'<fes:PropertyIsEqualTo><fes:ValueReference>{name}</fes:ValueReference><fes:Literal>{value}</fes:Literal></fes:PropertyIsEqualTo>'
    region = equal('TERYT','1465') + equal('LOK_FUNKCJA','mieszkalna')
    version = f'<fes:PropertyIsGreaterThanOrEqualTo><fes:ValueReference>TRAN_WERSJA_ID</fes:ValueReference><fes:Literal>{since}T00:00:00</fes:Literal></fes:PropertyIsGreaterThanOrEqualTo>'
    filter_xml = f'<fes:Filter xmlns:fes="http://www.opengis.net/fes/2.0"><fes:And>{region}{version}</fes:And></fes:Filter>'
    params = dict(SERVICE='WFS',REQUEST='GetFeature',VERSION='2.0.0',TYPENAMES='ms:lokale',COUNT=500,FILTER=filter_xml,SORTBY='gid A',PROPERTYNAME=FIELDS.replace('SHAPE','GEOMETRIA,gid'),SRSNAME='EPSG:2180')
    results, ids = [], set()
    while True:
        params['STARTINDEX'] = len(results)
        xml = national_xml(params,get)
        members = xml.findall('.//{*}lokale')
        for member in members:
            gid = member.findtext('{*}gid')
            if gid in ids:
                raise RuntimeError('National RCN pagination returned duplicate GIS identifiers')
            ids.add(gid)
            props = {key: member.findtext('{*}'+key) for key in FIELDS.split(',') if key != 'SHAPE'}
            for field in ('TRAN_WERSJA_ID','DOK_DATA'):
                props[field] = member.findtext('{*}'+field+'/{*}timePosition')
            for field in ('LOK_LICZBA_IZB','LOK_NR_KOND','LOK_POW_UZYT','LOK_CENA_BRUTTO','NIER_CENA_BRUTTO','TRAN_CENA_BRUTTO'):
                props[field] = float(props[field]) if props[field] else None
            pos = member.findtext('.//{*}GEOMETRIA//{*}pos')
            coord = None
            if pos:
                north,east = map(float,pos.split())
                coord = transformer.transform(east,north)
            results.append(dict(properties=props,geometry={'coordinates':coord} if coord else None))
        if len(members)<500:
            return results


def normalize_version(value):
    if pd.isna(value):
        return None
    stamp = pd.Timestamp(value)
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize('Europe/Warsaw',ambiguous=False,nonexistent='shift_forward')
    return stamp.tz_convert('UTC').isoformat()


def update_wfs(data, get):
    root = data/'rcn/wfs'
    manifest_path = root/'manifest.json'
    output = root/'changes.parquet'
    root.mkdir(exist_ok=True,parents=True)
    bootstrap = Path(__file__).parent/'bootstrap/wfs'
    if not output.exists() and (bootstrap/'changes.parquet').exists():
        shutil.copyfile(bootstrap/'changes.parquet',output)
        shutil.copyfile(bootstrap/'manifest.json',manifest_path)
    previous = json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else {}
    latest = previous.get('latest_source_version')
    since = (date.fromisoformat(latest[:10])-timedelta(days=7)).isoformat() if latest and latest!='nan' else '2026-11-25'
    municipal_error = None
    provider_latest = None
    try:
        records = city_pages(since,get)
        source,source_url = 'Warsaw RCN WFS',URL
        provider_latest = max((r['properties'].get('TRAN_WERSJA_ID') for r in records if r['properties'].get('TRAN_WERSJA_ID')),default=None)
    except Exception as exc:
        municipal_error = f'{type(exc).__name__}: {exc}'
        print(f'::warning::Municipal WFS not reachable, checking national Geoportal: {municipal_error}',flush=True)
        records = national_pages(since,get)
        provider_latest = national_latest(get)
        source,source_url = 'National Geoportal RCN WFS',NATIONAL
        if latest and (not provider_latest or pd.Timestamp(normalize_version(provider_latest)) < pd.Timestamp(normalize_version(latest))):
            raise RuntimeError(f'National RCN fallback is behind the stored version: provider={provider_latest}, stored={latest}. Municipal error: {municipal_error}')
    rows = []
    features = json.loads((Path(__file__).parent/'warsaw_districts_prg.geojson').read_text(encoding='utf-8'))['features']
    codes = {f['properties']['kod'][:6]: f['properties']['nazwaJednostki'].removesuffix(' - dzielnica') for f in features}
    from parse_primary import district
    for feature in records:
        p = feature['properties']
        geom = feature.get('geometry') or {}
        coord = geom.get('coordinates') or [None,None]
        lon,lat = coord[:2]
        tid = p.get('TRAN_LOKALNY_ID_IIP')
        cid = p.get('LOK_ID_LOKALU')
        locality = codes.get(str(cid)[:6]) or district(lon,lat)
        if tid and cid:
            identity = f'{tid}|{cid}'
        else:
            identity = json.dumps([tid,cid,p.get('LOK_POW_UZYT'),p.get('LOK_CENA_BRUTTO'),p.get('DOK_DATA'),lon,lat])
        rows.append(dict(source_key=hashlib.sha256(identity.encode()).hexdigest(),transaction_id=tid,cadastral_id=cid,source_version=p.get('TRAN_WERSJA_ID'),deed_date=p.get('DOK_DATA'),market={'rynekPierwotny':'primary','rynekWtorny':'secondary'}.get(p.get('TRAN_RODZAJ_RYNKU'),'unknown'),deal_type=p.get('TRAN_RODZAJ_TRANS'),property_type=p.get('NIER_RODZAJ'),right=p.get('NIER_PRAWO'),share=p.get('NIER_UDZIAL'),unit_price_pln=p.get('LOK_CENA_BRUTTO'),property_price_pln=p.get('NIER_CENA_BRUTTO'),transaction_price_pln=p.get('TRAN_CENA_BRUTTO'),price_pln=p.get('LOK_CENA_BRUTTO'),area_m2=p.get('LOK_POW_UZYT'),rooms=p.get('LOK_LICZBA_IZB'),floor=p.get('LOK_NR_KOND'),longitude=lon,latitude=lat,district=locality,source_address=p.get('LOK_ADRES'),source=source))
    root.mkdir(exist_ok=True,parents=True)
    if rows:
        current = pd.DataFrame(rows)
        current['deed_date'] = pd.to_datetime(current.deed_date,errors='coerce',utc=True).dt.tz_convert('Europe/Warsaw').dt.strftime('%Y-%m-%d')
        current['source_version'] = current.source_version.map(normalize_version)
        current['price_per_m2'] = current.price_pln/current.area_m2
        current['usable_basic'] = current.deed_date.notna() & current.market.isin(['primary','secondary']) & current.price_pln.gt(0) & current.area_m2.gt(0)
        combined = pd.concat([pd.read_parquet(output),current],ignore_index=True) if output.exists() else current
        combined['source_version'] = combined.source_version.map(normalize_version)
        combined = combined.sort_values('source_version').drop_duplicates('source_key',keep='last')
        combined.to_parquet(output,index=False)
    elif output.exists():
        combined = pd.read_parquet(output)
    else:
        combined = pd.DataFrame(columns=['transaction_id','cadastral_id','source_version','market'])
    archives = pd.concat([pd.read_parquet(f,columns=['transaction_id','cadastral_id']) for f in (data/'rcn').glob('*.parquet')],ignore_index=True).dropna().drop_duplicates()
    known = combined.dropna(subset=['transaction_id','cadastral_id'])
    overlap = known.merge(archives,on=['transaction_id','cadastral_id'],how='inner')
    summary = dict(source=source,source_url=source_url,municipal_error=municipal_error,provider_latest_version=provider_latest,checked_date=str(date.today()),requested_from=since,downloaded_rows=len(rows),stored_changes=len(combined),overlap_with_archive=len(overlap),additional_identifiable_records=len(known)-len(overlap),market_counts=combined.market.value_counts().to_dict(),latest_source_version=str(combined.source_version.max()))
    manifest_path.write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print('RCN WFS',summary,flush=True)
    return summary
