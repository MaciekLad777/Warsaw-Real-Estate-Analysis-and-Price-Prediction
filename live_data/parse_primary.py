"""Normalize public developer price list snapshots and measure observed coverage."""

import csv
import io
import json
import re
import sys
import unicodedata
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree as ET

import pandas as pd

BASE = Path(__file__).resolve().parent
from python_calamine import CalamineWorkbook
from shapely.geometry import shape, Point

DISTRICTS = {f['properties']['nazwaJednostki'].removesuffix(' - dzielnica'):shape(f['geometry']) for f in json.loads((BASE/'warsaw_districts_prg.geojson').read_text(encoding='utf-8'))['features']}


def norm(value):
    value = str(value or '').lower().replace('ł','l').replace('²','2')
    value = ' '.join(''.join(c for c in unicodedata.normalize('NFKD',value) if not unicodedata.combining(c)).split())
    return re.sub(r'\bm\s+2\b','m2',value)


def value(v):
    s = str(v).strip() if v is not None else ''
    return None if norm(s) in ('','x','nan','none','brak','-','nie dotyczy','n/a') else s


def number(v):
    s = value(v)
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        pass
    s = re.sub(r'[^0-9.,\-]','',s)
    if ',' in s:
        s = s.replace('.','').replace(',','.')
    try:
        return float(s)
    except ValueError:
        return None


def decode(data):
    for enc in ['utf-8-sig','cp1250','iso-8859-2']:
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    raise ValueError('Unknown text encoding')


def flatten_json(data):
    # Find plausible record arrays, including a top-level object with an offers array.
    if isinstance(data,list) and data and all(isinstance(item,dict) for item in data):
        return [pd.json_normalize(data)]
    if isinstance(data,dict):
        tables = []
        for value in data.values():
            if isinstance(value,(list,dict)):
                tables.extend(flatten_json(value))
        return tables or [pd.json_normalize(data)]
    return []


def table(rows):
    rows = [list(row) for row in rows if any(value(v) for v in row)]
    for i, row in enumerate(rows[:30]):
        headers = [norm(v) for v in row]
        if sum('cena' in v or 'price' in v for v in headers) and sum('lokal' in v or 'mieszkan' in v or 'adres' in v or 'inwestyc' in v or 'metraz' in v or 'm2' in v for v in headers) >= 2:
            width = len(row)
            names = [str(x) for x in row]
            names = [f'{name} [{j}]' if names.count(name)>1 else name for j,name in enumerate(names)]
            return pd.DataFrame([r[:width]+[None]*max(0,width-len(r)) for r in rows[i+1:]],columns=names)
    raise ValueError('No apartment-price header identified')


def read(data):
    start = data[:200].lstrip(b'\xef\xbb\xbf \r\n\t')
    if data.startswith((b'PK\x03\x04', b'\xd0\xcf\x11\xe0')):
        workbook = CalamineWorkbook.from_filelike(io.BytesIO(data))
        frames=[]
        for name in workbook.sheet_names:
            try: frames.append(table(workbook.get_sheet_by_name(name).to_python()))
            except ValueError: continue
        return frames
    if start.startswith((b'{',b'[')):
        return flatten_json(json.loads(decode(data)))
    if start.startswith(b'<'):
        element = ET.fromstring(data)
        sheets = element.findall('.//{*}Worksheet')
        if sheets:
            frames=[]
            for sheet in sheets:
                rows=[[cell.findtext('{*}Data') for cell in row.findall('{*}Cell')] for row in sheet.findall('.//{*}Row')]
                try:frames.append(table(rows))
                except ValueError:continue
            return frames
        # XML APIs with repeating leaf-only record nodes.
        groups={}
        for item in element.iter():
            if len(item)>=3 and all(len(child)==0 for child in item):
                groups.setdefault(item.tag,[]).append({c.tag.rsplit('}',1)[-1]:c.text for c in item})
        return [pd.DataFrame(rows) for rows in groups.values() if rows]
    if start.startswith(b'%PDF') or b'\x00' in start:
        return []
    s=decode(data)
    # Free-text fields can contain more punctuation than the header has columns.
    candidates = []
    for delimiter in (';', ',', '\t'):
        reader = csv.reader(io.StringIO(s), delimiter=delimiter)
        try:
            candidates.append(table(list(reader)))
        except ValueError:
            continue
    if candidates:
        return [max(candidates, key=lambda frame: len(frame.columns))]
    raise ValueError('No apartment-price header identified')


def choose(columns, predicate):
    return next((c for c,n in columns if predicate(n)),None)


def mapping(frame):
    cols=[(c,norm(c)) for c in frame.columns]
    invest=lambda n: not any(x in n for x in ('siedzib','prowadzona sprzedaz','prowadzona jest sprzedaz','biur','sprzedawcy','pomieszczen','praw niezb','innych swiadczen'))
    idcol=choose(cols,lambda n:invest(n) and any(x in n for x in ('identyfikator lokalu','oznaczenie lokalu','numer lokalu','nr lokalu','unit_id','id lokalu','id mieszkania','numer mieszkania','nr mieszkania','nr produktu','numer produktu','identyfikator produktu')) and 'adres' not in n)
    price_m2=choose(cols,lambda n:invest(n) and ('cena' in n or 'price' in n) and ('m2' in n or 'sqm' in n or 'metr kw' in n) and not any(x in n for x in ('data','calo','calkowit','ilocz','uwzgledniajaca','lokalu stanowiaca','lokalu mieszkalnego lub domu jednorodzinnego bedacych')))
    price=choose(cols,lambda n:invest(n) and ('cena' in n or 'price' in n) and not any(x in n for x in ('data','historia','uwzgledniajaca','praw','pomieszczen','dodatk','przynalez','miejsc postoj','cena za m2','cena 1 m2','cena m 2','cena m2','price_per','price per','metr kw')) and ('lokal' in n or 'mieszkan' in n or 'calkowit' in n or n in ('cena','cena [pln]','price','cena brutto')))
    city=choose(cols,lambda n:invest(n) and ('miejscowosc' in n or 'miasto' in n or n in ('city','locality')) and ('lokalizac' in n or 'inwestycj' in n or 'adresu lokalu' in n or n in ('miejscowosc','miasto','city','locality')))
    if not city:city=choose(cols,lambda n:invest(n) and 'gmina' in n and ('lokalizac' in n or 'inwestycj' in n))
    return {'unit_id':idcol,'price_per_m2':price_m2,'price_pln':price if price!=price_m2 else None,'city':city,'area_m2':choose(cols,lambda n:invest(n) and ('powierzchni' in n or 'metraz' in n or 'area' in n) and not any(x in n for x in ('cena','price','pomieszczen','przynalez','dzialk','garaz'))),'investment':choose(cols,lambda n:invest(n) and ('nazwa inwestycji' in n or 'nazwa przedsiewziecia' in n or n in ('inwestycja','investment','projekt'))),'street':choose(cols,lambda n:invest(n) and 'ulica' in n and ('lokalizac' in n or 'inwestycj' in n or 'adresu lokalu' in n or n=='ulica')),'building':choose(cols,lambda n:invest(n) and ('numer nieruchomosci' in n or 'nr nieruchomosci' in n or 'numer budynku' in n or 'nr budynku' in n) and ('lokalizac' in n or 'inwestycj' in n or 'adresu lokalu' in n or n in ('numer budynku','nr budynku'))),'postal_code':choose(cols,lambda n:invest(n) and 'kod pocztowy' in n and ('lokalizac' in n or 'adresu lokalu' in n or n=='kod pocztowy')),'latitude':choose(cols,lambda n:invest(n) and ('szerokosc geograficzna' in n or n in ('latitude','lat'))),'longitude':choose(cols,lambda n:invest(n) and ('dlugosc geograficzna' in n or n in ('longitude','lon','lng'))),'valid_from':choose(cols,lambda n:invest(n) and 'data' in n and 'cena' in n and ('m2' in n or 'metr' in n)),'status':choose(cols,lambda n:n in ('status','status lokalu','dostepnosc','availability','status mieszkania')),'rooms':choose(cols,lambda n:'liczba pokoi' in n or 'ilosc pokoi' in n or 'ilosc pokoje' in n or n in ('pokoje','rooms')),'floor':choose(cols,lambda n:'kondygnacja' in n or n in ('pietro','pierto','floor')),'property_type':choose(cols,lambda n:n in ('rodzaj nieruchomosci','rodzaj lokalu','typ lokalu','typ nieruchomosci','property_type','rodzaj produktu')),'developer_tax_id':choose(cols,lambda n:'nip' in n or n=='numer identyfikacji podatkowej')}


@lru_cache(maxsize=20000)
def district(lon,lat):
    if lon is None or lat is None or not 20.7<lon<21.4 or not 52<lat<52.6:
        return None
    p=Point(lon,lat)
    return next((name for name,polygon in DISTRICTS.items() if polygon.covers(p)),None)


def normalize(frame, resource):
    names=mapping(frame)
    if not names['price_per_m2'] and not names['price_pln']:
        return [],names
    if not names['city'] and not (names['latitude'] and names['longitude']):
        return [],names
    rows=[]
    for row in frame.to_dict('records'):
        item={key:value(row.get(col)) if col else None for key,col in names.items()}
        for k in ('price_per_m2','price_pln','area_m2','latitude','longitude','rooms','floor'):
            item[k]=number(item[k])
        item['district']=district(item['longitude'],item['latitude'])
        city=norm(item['city'])
        if not (city in ('warszawa','m. st. warszawa','m.st. warszawa','m st warszawa','warsaw','miasto stoleczne warszawa') or item['district']):
            continue
        if item['price_per_m2'] is None and item['price_pln'] is None:
            continue
        item['area_derived']=False
        if item['area_m2'] is None and item['price_pln'] and item['price_per_m2'] and item['price_per_m2']>0:
            item['area_m2']=item['price_pln']/item['price_per_m2']; item['area_derived']=True
        if item['price_per_m2'] is None and item['price_pln'] and item['area_m2'] and item['area_m2']>0:
            item['price_per_m2']=item['price_pln']/item['area_m2']
        item.update(dataset_id=resource['dataset_id'],resource_id=resource['resource_id'],snapshot_date=resource['date'],source_sha256=resource['sha256'])
        rows.append(item)
    return rows,names

