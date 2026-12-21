"""Evaluate a challenger on a distinct mature period without replacing the active model."""
import argparse
import hashlib
import json
from pathlib import Path
import pandas as pd

from .valuation_monitor import deed_population, metrics, MIN_MONTH_N, NEW_MONTHS


def review_window(model, maturity):
    """Last three full mature months; candidate training ends 180 days before test."""
    mature_date=pd.Timestamp(maturity).normalize()
    if not mature_date.is_month_end:
        mature_date=mature_date-pd.offsets.MonthEnd(1)
    last=mature_date.to_period('M')
    first=last-2
    origin=first.start_time
    end=last.end_time.normalize()
    lagged=origin-pd.Timedelta(days=180)
    train_end=lagged if lagged.is_month_end else lagged-pd.offsets.MonthEnd(1)
    release_month=pd.Timestamp(model['as_of']).to_period('M')
    train_month=pd.Timestamp(model['train_cutoff']).to_period('M')
    if first<=release_month or train_end.to_period('M').ordinal-train_month.ordinal<NEW_MONTHS:
        return None
    return {'origin':str(origin.date()),'end':str(end.date()),'candidate_train_cutoff':str(train_end.date())}


def release_gate(rows):
    """All three supported segments, equal-weight MAE, primary geo cluster interval."""
    required={'geo/primary','geo/secondary','district/primary'}
    if {r['segment'] for r in rows}!=required or not all(r['supported'] for r in rows):
        return {'status':'insufficient_evaluation_support','pass':False}
    mean_old=sum(r['champion']['mae_pln_m2'] for r in rows)/len(rows)
    mean_new=sum(r['challenger']['mae_pln_m2'] for r in rows)/len(rows)
    failures=[]
    if mean_old<=0 or mean_new>mean_old*.95: failures.append('less_than_5_percent_mean_improvement')
    for r in rows:
        old=r['champion']; new=r['challenger']; segment=r['segment']
        if new['mae_pln_m2']>old['mae_pln_m2']*1.05: failures.append(segment+':mae_regression')
        if abs(new['median_bias_pct'])>5: failures.append(segment+':bias')
        if new['coverage_80']<.75 or new['coverage_90']<.85: failures.append(segment+':interval_undercoverage')
        if segment=='geo/primary' and r['paired']['ci_high_pln_m2']>=0: failures.append(segment+':uncertain_improvement')
    return {'pass':not failures,'status':'eligible_for_release_review' if not failures else 'retain_champion',
            'relative_mean_mae_improvement_pct':100*(1-mean_new/mean_old) if mean_old>0 else None,'failures':failures}


def evaluate(bundle,raw,window):
    from .valuation_model import ValuationModel
    from .valuation_research import intervals
    from .price_driver_models import paired_mae_interval
    data=deed_population(raw)
    train=data[data.valuation_date.le(window['candidate_train_cutoff'])]
    test=data[data.valuation_date.between(window['origin'],window['end']) & data.district.isin(bundle['districts'])].copy()
    # Use the same building-cluster proxy and fallback geography as Stage 3.
    test['cluster']=test.district.astype(str)+'/'+test.street.fillna('').astype(str)+'/'+test.building.fillna('').astype(str)
    absent=test.street.isna()|test.building.isna()
    test.loc[absent,'cluster']=test.loc[absent,'district'].astype(str)+'/'+test.loc[absent,'longitude'].round(4).astype(str)+'/'+test.loc[absent,'latitude'].round(4).astype(str)
    rows=[]
    for mode in ('geo','district'):
        challenger=ValuationModel(bundle['models'][mode].recipe,mode).fit(train)
        cohort=test if mode=='geo' else test[test.market.eq('primary')]
        for market,g in cohort.groupby('market'):
            monthly=g.groupby(g.valuation_date.dt.to_period('M')).size()
            supported=len(monthly)==3 and monthly.ge(MIN_MONTH_N).all()
            old=intervals(g.assign(prediction=bundle['models'][mode].predict(g)),bundle['calibration'][mode])
            new=intervals(g.assign(prediction=challenger.predict(g)),bundle['calibration'][mode])
            paired=paired_mae_interval(g.target_price_per_m2,old.prediction,new.prediction,g.cluster) if supported else {}
            rows.append({'segment':f'{mode}/{market}','supported':bool(supported),
                         'monthly_n':{str(k):int(v) for k,v in monthly.items()},
                         'champion':metrics(old),'challenger':metrics(new),'paired':paired})
    return rows


def main(data,quality,model,out):
    import joblib
    prior=json.loads(quality.read_text(encoding='utf-8')); manifest=json.loads((data/'manifest.json').read_text(encoding='utf-8'))
    model_hash=hashlib.file_digest(model.open('rb'),'sha256').hexdigest()
    if prior['model_sha256']!=model_hash or prior['source_revision']!=manifest['data_revision'] or prior['as_of']!=manifest['as_of']:
        raise ValueError('Monitoring report, active model and foundation must share one vintage')
    bundle=joblib.load(model)
    window=review_window(bundle,prior['mature_through'])
    result={'as_of':prior['as_of'],'champion_sha256':model_hash,'source_revision':prior['source_revision'],
            'window':window,'automatic_promotion':False}
    if prior['review']['status']!='challenger_review_due' or window is None:
        result['gate']={'status':'awaiting_review_and_independent_mature_test_window','pass':False}
    else:
        rows=evaluate(bundle,pd.read_parquet(data/'transactions.parquet'),window)
        result['segments']=rows
        result['gate']=release_gate(rows)
    out.mkdir(parents=True,exist_ok=True)
    (out/'challenger_review.json').write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf-8')
    print(json.dumps(result['gate'],indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['data','quality','model','out']: p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args(); main(a.data,a.quality,a.model,a.out)
