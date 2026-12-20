"""Extract residential transactions from the official Warsaw RCN archives."""

import collections
import json
import re
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from xml.etree import ElementTree as ET

import pandas as pd

BASE = Path(__file__).resolve().parents[1]
from pyproj import Transformer

GML = '{http://www.opengis.net/gml/3.2}'
XLINK = '{http://www.w3.org/1999/xlink}'
UUID = re.compile(r'[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}', re.I)


def key(value):
    match = UUID.search(value or '')
    return match.group().lower() if match else value


def text(element, name):
    return element.findtext('{*}' + name)


def refs(element, name):
    return [key(child.get(XLINK + 'href')) for child in element.findall('{*}' + name)]


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_archive(path, output):
    statistics = output.with_suffix('.json')
    transactions, properties, units, documents, addresses = {}, {}, {}, {}, {}
    counts = collections.Counter()
    transformer = Transformer.from_crs(2178, 4326, always_xy=True)
    with zipfile.ZipFile(path) as archive, archive.open(archive.namelist()[0]) as source:
        root = None
        for event, member in ET.iterparse(source, events=('start', 'end')):
            if root is None:
                root = member
            if event != 'end' or not member.tag.endswith('featureMember'):
                continue
            element = member[0]
            identifier = key(element.get(GML + 'id'))
            kind = element.tag.rsplit('}', 1)[-1]
            counts[kind] += 1
            if kind == 'RCN_Transakcja':
                transactions[identifier] = (text(element, 'rodzajRynku'), text(element, 'rodzajTransakcji'), number(text(element, 'cenaTransakcjiBrutto')), refs(element, 'podstawaPrawna'), refs(element, 'nieruchomosc'))
            elif kind == 'RCN_Nieruchomosc':
                properties[identifier] = (text(element, 'rodzajNieruchomosci'), text(element, 'rodzajPrawaDoNieruchomosci'), text(element, 'udzialWPrawieDoNieruchomosci'), number(text(element, 'cenaNieruchomosciBrutto')), refs(element, 'lokal'))
            elif kind == 'RCN_Lokal':
                if text(element, 'funkcjaLokalu') == '1':
                    point = element.find('.//' + GML + 'Point')
                    coords = point.findtext(GML + 'pos') if point is not None else None
                    lon = lat = None
                    if coords and len(coords.split()) == 2:
                        north, east = map(float, coords.split())
                        if point.get('srsName', '').endswith('2178'):
                            lon, lat = transformer.transform(east, north)
                        elif point.get('srsName', '').endswith('2180'):
                            lon, lat = Transformer.from_crs(2180, 4326, always_xy=True).transform(east, north)
                        if lon is not None and not (20.7 <= lon <= 21.4 and 52.0 <= lat <= 52.5):
                            lon = lat = None
                    units[identifier] = (text(element, 'idLokalu'), number(text(element, 'powUzytkowaLokalu')), number(text(element, 'cenaLokaluBrutto')), number(text(element, 'liczbaIzb')), number(text(element, 'nrKondygnacji')), lon, lat, refs(element, 'adresBudynkuZLokalem'))
            elif kind == 'RCN_Dokument':
                documents[identifier] = text(element, 'dataSporzadzeniaDokumentu')
            elif kind == 'RCN_Adres':
                addresses[identifier] = (text(element, 'miejscowosc'), text(element, 'ulica'), text(element, 'numerPorzadkowy'))
            root.clear()

    rows = []
    for tid, (market, deal_type, total_price, docs, prop_refs) in transactions.items():
        dates = sorted({documents[d] for d in docs if documents.get(d)})
        for pid in prop_refs:
            prop = properties.get(pid)
            if not prop:
                continue
            kind, right, share, property_price, unit_refs = prop
            for uid in unit_refs:
                unit = units.get(uid)
                if not unit:
                    continue
                cadastral_id, area, unit_price, rooms, floor, lon, lat, address_refs = unit
                address = next((addresses[a] for a in address_refs if a in addresses), (None, None, None))
                price = unit_price
                price_source = 'unit'
                if price is None and len(unit_refs) == 1:
                    price, price_source = property_price, 'property'
                if price is None and len(prop_refs) == 1 and len(unit_refs) == 1:
                    price, price_source = total_price, 'transaction'
                rows.append(dict(transaction_id=tid, property_id=pid, unit_id=uid, cadastral_id=cadastral_id, deed_date=dates[0] if len(dates) == 1 else None, market={'1':'primary','2':'secondary'}.get(market,'unknown'), deal_type=deal_type, property_type=kind, right=right, share=share, unit_price_pln=unit_price, property_price_pln=property_price, transaction_price_pln=total_price, price_pln=price, price_source=price_source, area_m2=area, rooms=rooms, floor=floor, longitude=lon, latitude=lat, city=address[0], street=address[1], building=address[2], transaction_property_count=len(prop_refs), property_unit_count=len(unit_refs), source_archive=path.name))
    df = pd.DataFrame(rows)
    output.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output, index=False)
    result = {'archive': path.name, 'feature_counts': dict(counts), 'residential_objects': len(units), 'linked_rows': len(df), 'distinct_transactions': int(df.transaction_id.nunique()), 'date_min': str(df.deed_date.dropna().min()), 'date_max': str(df.deed_date.dropna().max()), 'market': df.market.value_counts().to_dict(), 'missing': df[['deed_date','price_pln','area_m2','latitude','rooms','floor']].isna().sum().to_dict()}
    statistics.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
    print(result, flush=True)
    return result

