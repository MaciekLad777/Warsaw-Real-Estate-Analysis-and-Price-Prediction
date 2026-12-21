"""Replay frozen, semiannual and quarterly valuation refresh policies on common deeds."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from .valuation_model import ValuationModel, RECIPES
from .valuation_research import cutoff, calibrate, intervals
from .valuation_monitor import deed_population, metrics, score_health, cohort_metrics

ORIGINS=pd.to_datetime(['2025-01-01','2025-04-01','2025-07-01','2025-10-01','2026-01-01','2026-04-01'])
POLICIES={'frozen':None,'semiannual':2,'quarterly':1}
MODES={'geo':'xgb-trend-deep','district':'lasso'}


def fit_at(data,origin,recipe,mode):
    train=data[data.valuation_date.le(cutoff(origin))]
    assert not train.empty
    print(mode,str(origin.date()),len(train),flush=True)
    return ValuationModel(recipe,mode).fit(train)


def run(data_dir,offers,model_path,out):
    out.mkdir(parents=True,exist_ok=True)
    data=deed_population(pd.read_parquet(data_dir/'transactions.parquet'))
    # Calibration is fixed before the first replay origin. The 2024-Q4 residuals
    # are available under the 180-day maturity assumption only in 2025-Q3.
    # For Jan-2025 a 2024-Q1 residual window has insufficient prior training.
    # Use Apr-Jun 2024 (mature by Jan 2025) under the same 180-day train cutoff.
    predictions=[]; rows=[]
    for mode,name in MODES.items():
        recipe=next(r for r in RECIPES if r.name==name)
        cal_origin=pd.Timestamp('2024-04-01')
        cal=fit_at(data,cal_origin,recipe,mode)
        cal_data=data[data.valuation_date.between(cal_origin,'2024-06-30')].copy()
        cal_data['prediction']=cal.predict(cal_data)
        bands=calibrate(cal_data)
        fitted={}
        for i,origin in enumerate(ORIGINS):
            end=min(origin+pd.offsets.QuarterEnd(),pd.Timestamp('2026-05-31'))
            val=data[data.valuation_date.between(origin,end)].copy()
            if mode=='district': val=val[val.market.eq('primary')].copy()
            for policy,period in POLICIES.items():
                ref=ORIGINS[0 if period is None else i//period*period]
                if ref not in fitted: fitted[ref]=fit_at(data,ref,recipe,mode)
                part=val[['transaction_key','valuation_date','market','district','target_price_per_m2']].copy()
                part['prediction']=fitted[ref].predict(val)
                part=intervals(part,bands)
                part['mode']=mode; part['policy']=policy; part['origin']=str(origin.date())
                part['train_cutoff']=str(cutoff(ref).date()); part['month']=part.valuation_date.dt.to_period('M').astype(str)
                part['split']='development' if origin.year==2025 else 'retrospective_test'
                predictions.append(part)
                for market,g in part.groupby('market'):
                    rows.append({'mode':mode,'market':market,'policy':policy,'origin':str(origin.date()),
                                 'training_cutoff':str(cutoff(ref).date()),'split':part.split.iloc[0],**metrics(g)})
    table=pd.DataFrame(rows)
    table.to_csv(out/'refresh_backtest.csv',index=False)
    all_predictions=pd.concat(predictions,ignore_index=True)
    all_predictions.to_parquet(out/'refresh_predictions.parquet',index=False)
    month=[]
    for policy,group in all_predictions.groupby('policy'):
        month.extend({'policy':policy,**r} for r in cohort_metrics(group))
    pd.DataFrame(month).to_csv(out/'refresh_monthly_diagnostics.csv',index=False)
    segments=table.groupby(['split','policy','mode','market']).agg(mae=('mae_pln_m2','mean'),mdape=('median_ape_pct','mean'),
              bias=('median_bias_pct','mean'),coverage80=('coverage_80','mean'),coverage90=('coverage_90','mean')).reset_index()
    segments.to_csv(out/'refresh_segment_summary.csv',index=False)
    overall=table.groupby(['split','policy']).mae_pln_m2.mean().unstack()
    winner=overall.loc['development'].idxmin()
    reference={'model_sha256':hashlib.file_digest(model_path.open('rb'),'sha256').hexdigest(),
               'release_as_of':'2026-12-20','snapshot':score_health(pd.read_parquet(offers))}
    (out/'offer_reference.json').write_text(json.dumps(reference,indent=2,allow_nan=False),encoding='utf-8')
    result={'development_winner':winner,'equal_segment_origin_mae':overall.to_dict(orient='index'),
            'policy_decision':'quarterly review; challenger evaluation required before replacement',
            'calibration_period':'2024-04-01 to 2024-06-30','model_recipe':MODES,
            'source_revision':'399ae1ed70a42d4d851a9fcbce94971aee2c3bfe'}
    (out/'refresh_summary.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(overall.to_string(),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['data','offers','model','out']: p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args(); run(a.data,a.offers,a.model,a.out)
