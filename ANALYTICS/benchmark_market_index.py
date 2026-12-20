"""Extract Warsaw aggregates from the public NBP BaRN workbook and compare index growth."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile
import pandas as pd
import numpy as np

SOURCE = 'https://static.nbp.pl/dane/rynek-nieruchomosci/ceny_mieszkan.xlsx'
NS = {'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
ROMAN = {'I':1,'II':2,'III':3,'IV':4}


def extract(workbook, out):
    with zipfile.ZipFile(workbook) as z:
        strings=[''.join(t.text or '' for t in s.findall('.//x:t',NS)) for s in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('x:si',NS)]
        rows=[]
        for sheet,market in [(2,'primary'),(3,'secondary')]:
            root=ET.fromstring(z.read(f'xl/worksheets/sheet{sheet}.xml')); data={}
            for row in root.findall('.//x:row',NS):
                values={}
                for c in row.findall('x:c',NS):
                    v=c.find('x:v',NS)
                    if v is not None and v.text is not None:
                        col=re.match(r'[A-Z]+',c.attrib['r']).group()
                        values[col]=strings[int(v.text)] if c.attrib.get('t')=='s' else v.text
                data[int(row.attrib['r'])]=values
            assert data[7]['P']=='Warszawa' and data[7]['AM']=='Warszawa'
            if market=='secondary': assert data[7]['BI']=='Warszawa' and 'q-o-q' in data[5]['AV']
            for row in data.values():
                found=re.fullmatch(r'(I|II|III|IV) (\d{4})',row.get('A',''))
                if not found or int(found[2])<2023: continue
                quarter=f'{found[2]}Q{ROMAN[found[1]]}'
                rows.append({'quarter':quarter,'market':market,'nbp_mean_asking_pln_m2':float(row['P']),'nbp_mean_deed_pln_m2':float(row['AM']),
                             'nbp_hedonic_qoq_pct':float(row['BI'])-100 if market=='secondary' and row.get('BI') else np.nan})
    out.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(rows).to_csv(out/'nbp_reference.csv',index=False)
    (out/'nbp_source.json').write_text(json.dumps({'source':SOURCE,'sha256':hashlib.file_digest(workbook.open('rb'),'sha256').hexdigest(),'retrieved':'2026-12-20','scope':'Warsaw only, 2023 onward; original workbook columns P, AM and BI; NBP uses Dec-Feb, Mar-May, Jun-Aug, Sep-Nov observation quarters.'},indent=2))


def compare(reference,index,out):
    ref=pd.read_csv(reference); monthly=pd.read_csv(index); rows=[]
    for calendar,shift in [('calendar_quarter',0),('nbp_observation_quarter',1)]:
        g=monthly.copy(); g['quarter']=(pd.PeriodIndex(g.month,freq='M')+shift).asfreq('Q').astype(str)
        q=g.groupby(['market','quarter']).agg(months=('month','size'),hedonic=('hedonic_index','mean'),raw=('raw_index','mean'),stratified=('stratified_index','mean')).reset_index()
        q=q[q.months.eq(3)].merge(ref,on=['market','quarter'],how='inner').sort_values(['market','quarter'])
        for market,frame in q.groupby('market'):
            frame=frame.copy(); frame['rcn_hedonic_qoq_pct']=frame.hedonic.pct_change()*100; frame['rcn_raw_qoq_pct']=frame.raw.pct_change()*100; frame['rcn_stratified_qoq_pct']=frame.stratified.pct_change()*100
            frame['nbp_mean_qoq_pct']=frame.nbp_mean_deed_pln_m2.pct_change()*100; frame['calendar']=calendar
            rows.append(frame)
    result=pd.concat(rows,ignore_index=True); result.to_csv(out/'nbp_comparison.csv',index=False)
    scores=[]
    for (calendar,market),part in result.groupby(['calendar','market']):
        for benchmark in ['nbp_mean_qoq_pct','nbp_hedonic_qoq_pct']:
            for method in ['rcn_hedonic_qoq_pct','rcn_raw_qoq_pct','rcn_stratified_qoq_pct']:
                x=part[[method,benchmark]].dropna()
                if len(x)<2: continue
                scores.append({'calendar':calendar,'market':market,'benchmark':benchmark,'method':method,'quarters':len(x),'mae_pp':(x[method]-x[benchmark]).abs().mean(),'correlation':x[method].corr(x[benchmark]),'direction_agreement':(np.sign(x[method])==np.sign(x[benchmark])).mean()})
    pd.DataFrame(scores).to_csv(out/'nbp_comparison_metrics.csv',index=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--workbook',type=Path); p.add_argument('--reference',type=Path); p.add_argument('--index',type=Path); p.add_argument('--out',type=Path,required=True); a=p.parse_args()
    if a.workbook: extract(a.workbook,a.out)
    if a.reference and a.index: compare(a.reference,a.index,a.out)
