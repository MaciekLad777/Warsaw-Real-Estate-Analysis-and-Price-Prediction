"""Locked temporal experiments, uncertainty validation and weekly scoring."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import subprocess
import joblib
import numpy as np
import pandas as pd
from .valuation_model import ValuationModel, RECIPES, CORE, geo_available, features
from .price_driver_models import metric_values, paired_mae_interval

DEV = [('2024-04-01','2024-06-30'),('2024-07-01','2024-09-30'),('2024-10-01','2024-12-31')]
CAL = [('2025-01-01','2025-03-31'),('2025-04-01','2025-06-30')]
TEST = [('2026-01-01','2026-03-31'),('2026-04-01','2026-05-31')]
RECENT = [('2025-07-01','2025-09-30'),('2025-10-01','2025-12-31')]
MODES = ['geo','district']


def cutoff(origin,lag=180):
    date = pd.Timestamp(origin)-pd.Timedelta(days=lag)
    return date if date.is_month_end else date-pd.offsets.MonthEnd(1)


def split(data, window, lag=180):
    origin,end = map(pd.Timestamp,window)
    return data[data.valuation_date.le(cutoff(origin,lag))],data[data.valuation_date.between(origin,end)]


def measure(evaluation, predictions):
    actual = evaluation.target_price_per_m2.to_numpy()
    return {**metric_values(actual,predictions), 'total_mae_pln':float(np.mean(np.abs(actual-predictions)*evaluation.area_m2))}


def predict_window(data,window,recipe,mode,lag=180,train_data=None):
    train, val = split(data,window,lag)
    if train_data is not None:
        train = train_data[train_data.valuation_date.le(cutoff(window[0],lag))]
    model = ValuationModel(recipe,mode).fit(train)
    pred = model.predict(val)
    result = val[['transaction_key','valuation_date','market','district','area_m2','target_price_per_m2','building_key','block']].copy()
    result['prediction'] = pred; result['origin'] = window[0]; result['mode'] = mode
    result['unseen_building'] = ~val.building_key.isin(train.building_key)
    return result


def calibrate(frame):
    error = np.abs(np.log(frame.target_price_per_m2/frame.prediction))
    result = {}
    for market in ['primary','secondary']:
        scores = error[frame.market.eq(market)]
        if len(scores)<200: scores=error
        result[market] = {str(level):float(np.sort(scores)[min(len(scores)-1,int(np.ceil((len(scores)+1)*level))-1)]) for level in [.8,.9]}
    return result


def intervals(frame,calibration):
    frame=frame.copy()
    for level in ['0.8','0.9']:
        radius=frame.market.map({k:v[level] for k,v in calibration.items()})
        suffix=str(int(float(level)*100))
        frame['lower_'+suffix]=frame.prediction*np.exp(-radius)
        frame['upper_'+suffix]=frame.prediction*np.exp(radius)
    return frame


def diagnostics(frame,dimensions):
    rows=[]
    for dimension in dimensions:
        for value,g in frame.groupby(dimension,dropna=False):
            if len(g)<2: continue
            row={'dimension':dimension,'group':str(value),**measure(g,g.prediction.to_numpy())}
            for level in ['80','90']:
                row['coverage_'+level]=float(g.target_price_per_m2.between(g['lower_'+level],g['upper_'+level]).mean())
                row['width_'+level]=float((g['upper_'+level]-g['lower_'+level]).mean())
            rows.append(row)
    return rows


def score(bundle,offers):
    out=offers.copy(); out['prediction']=np.nan
    out['valuation_mode']='unavailable'; out['valuation_status']='missing district, invalid area or unsupported market'
    for col in ['lower_80','upper_80','lower_90','upper_90']: out[col]=np.nan
    valid=out.district.isin(bundle['districts']) & out.area_m2.between(15,250) & out.market.isin(['primary','secondary'])
    geo=geo_available(out)
    out.loc[valid & ~geo & out.market.eq('secondary'),'valuation_status']='secondary district-only model failed holdout benchmark'
    for mode,mask in [('geo',valid & geo),('district',valid & ~geo & out.market.eq('primary'))]:
        if not mask.any(): continue
        out.loc[mask,'prediction']=bundle['models'][mode].predict(out.loc[mask])
        v=intervals(out.loc[mask],bundle['calibration'][mode])
        for col in ['lower_80','upper_80','lower_90','upper_90']: out.loc[mask,col]=v[col].to_numpy()
        out.loc[mask,'valuation_mode']=mode; out.loc[mask,'valuation_status']='estimated'
    out['estimated_total_pln']=out.prediction*out.area_m2
    out['model_as_of']=bundle['as_of']
    out['training_cutoff']=bundle['train_cutoff']
    for col in ['lower_80','upper_80','lower_90','upper_90']: out[col+'_total_pln']=out[col]*out.area_m2
    out['asking_vs_estimate_pct']=100*(out.observed_asking_price_per_m2/out.prediction-1)
    return out


def main(data_dir,out):
    out.mkdir(parents=True,exist_ok=True)
    raw=pd.read_parquet(data_dir/'transactions.parquet')
    raw=raw[raw.broad_eligible].copy(); raw['valuation_date']=pd.to_datetime(raw.deed_date)
    raw=raw[raw.valuation_date.ge('2023-01-01') & raw.district.notna() & geo_available(raw)].copy()
    raw['building_key']=raw.district.astype(str)+'/'+raw.street.fillna('').astype(str)+'/'+raw.building.fillna('').astype(str)
    # Use coordinate cells where address keys are absent; deterministic ~2 km geographic blocks.
    raw['block']=(np.floor(raw.longitude*111*np.cos(np.deg2rad(52.23))/2).astype(int).astype(str)+'/'+np.floor(raw.latitude*111/2).astype(int).astype(str))
    missing=raw.street.isna() | raw.building.isna()
    raw.loc[missing,'building_key']=raw.loc[missing,'district'].astype(str)+'/'+raw.loc[missing,'longitude'].round(4).astype(str)+'/'+raw.loc[missing,'latitude'].round(4).astype(str)
    data=raw[raw.strict_eligible].copy()
    assert len(data[data.valuation_date.between('2026-01-01','2026-05-31')])==13229
    rows=[]; chosen={}; folds=[]
    for window in DEV+CAL+TEST+RECENT:
        train,val=split(data,window); folds.append({'origin':window[0],'evaluation_end':window[1],'train_cutoff':str(cutoff(window[0]).date()),'train_n':len(train),'evaluation_n':len(val)})
    pd.DataFrame(folds).to_csv(out/'folds.csv',index=False)
    for mode in MODES:
        for recipe in RECIPES:
            if mode=='district' and recipe.coordinates: continue
            for window in DEV:
                result=predict_window(data,window,recipe,mode)
                for market,g in result.groupby('market'):
                    rows.append({'mode':mode,'recipe':recipe.name,'origin':window[0],'market':market,**measure(g,g.prediction.to_numpy())})
                print(mode,recipe.name,window[0],round(measure(result,result.prediction.to_numpy())['mae_pln_m2']),flush=True)
        ranking=pd.DataFrame(rows).query('mode == @mode').groupby('recipe').mae_pln_m2.mean()
        selected=next(r for r in RECIPES if r.name in ranking and ranking[r.name]<=ranking.min()*1.01)
        chosen[mode]=selected
    pd.DataFrame(rows).to_csv(out/'development.csv',index=False)
    (out/'selection.json').write_text(json.dumps({k:v.__dict__ for k,v in chosen.items()},indent=2))
    held=[]; baseline_rows=[]; bootstrap=[]; sensitivity=[]; prod_cal={}; models={}; tests=[]; spatial=[]
    for mode in MODES:
        recipe=chosen[mode]
        for lag in [120,180,240]:
            pred=predict_window(data,DEV[-1],recipe,mode,lag)
            sensitivity.append({'mode':mode,'scenario':f'lag_{lag}',**measure(pred,pred.prediction.to_numpy())})
        pred=predict_window(data,DEV[-1],recipe,mode,train_data=raw)
        sensitivity.append({'mode':mode,'scenario':'broad_180',**measure(pred,pred.prediction.to_numpy())})
        cal=pd.concat([predict_window(data,w,recipe,mode) for w in CAL]); bands=calibrate(cal)
        test=pd.concat([predict_window(data,w,recipe,mode) for w in TEST]); test=intervals(test,bands)
        base=pd.concat([predict_window(data,w,RECIPES[0],mode) for w in TEST]); test['baseline']=base.prediction.to_numpy()
        for market,g in test.groupby('market'):
            baseline_rows.append({'mode':mode,'market':market,**measure(g,g.baseline.to_numpy())})
            bootstrap.append({'mode':mode,'market':market,**paired_mae_interval(g.target_price_per_m2,g.baseline,g.prediction,g.building_key)})
        test['all']='all'; test['month']=test.valuation_date.dt.to_period('M').astype(str)
        test['size_band']=pd.cut(test.area_m2,[0,40,60,80,np.inf]).astype(str)
        held.extend([{'mode':mode,**r} for r in diagnostics(test,['all','market','district','month','size_band','unseen_building','origin'])])
        tests.append(test)
        # Reserve a deterministic fifth of spatial blocks, excluding them from each fit.
        blocked=data.block.map(lambda x:int(hashlib.sha256(x.encode()).hexdigest()[:8],16)%5==0)
        for w in TEST:
            train,val=split(data,w); train=train[~blocked.loc[train.index]]; val=val[blocked.loc[val.index]]
            for candidate in [RECIPES[0],recipe]:
                estimate=ValuationModel(candidate,mode).fit(train).predict(val)
                spatial.append({'mode':mode,'recipe':candidate.name,'origin':w[0],**measure(val,estimate)})
        more=pd.concat([predict_window(data,w,recipe,mode) for w in RECENT]); prod_cal[mode]=calibrate(pd.concat([cal,more,test]))
        models[mode]=ValuationModel(recipe,mode).fit(data[data.valuation_date.le(cutoff('2026-12-20'))])
        print('Selected',mode,recipe.name,'holdout',measure(test,test.prediction.to_numpy()),flush=True)
    for name,value in [('holdout_metrics',held),('baseline',baseline_rows),('paired_bootstrap',bootstrap),('sensitivity',sensitivity),('spatial',spatial)]:
        pd.DataFrame(value).to_csv(out/(name+'.csv'),index=False)
    pd.concat(tests).to_parquet(out/'holdout_predictions.parquet',index=False)
    bundle={'models':models,'calibration':prod_cal,'districts':sorted(data.district.unique()),'as_of':'2026-12-20','train_cutoff':str(cutoff('2026-12-20').date())}
    joblib.dump(bundle,out/'valuation_model.joblib',compress=3)
    original=bundle
    bundle=joblib.load(out/'valuation_model.joblib')
    probe=data.sample(20,random_state=42)
    for mode in MODES:
        np.testing.assert_allclose(original['models'][mode].predict(probe),bundle['models'][mode].predict(probe),rtol=1e-10)
    offers=pd.read_parquet(data_dir/'valuation_scoring.parquet'); offers=offers[offers.valuation_date.eq(offers.valuation_date.max())].copy()
    scored=score(bundle,offers); scored.to_parquet(out/'latest_weekly_valuations.parquet',index=False)
    probe=offers.head(100).copy()
    changed=probe.copy(); changed['observed_asking_price_pln']*=2; changed['observed_asking_price_per_m2']*=2
    np.testing.assert_allclose(score(bundle,probe).prediction,score(bundle,changed).prediction,equal_nan=True)
    fallback=offers[offers.district.isin(bundle['districts']) & offers.area_m2.between(15,250)].head(1).copy()
    fallback['market']='secondary'; fallback['longitude']=np.nan
    assert score(bundle,fallback).prediction.isna().all()
    valid=scored.valuation_status.eq('estimated')
    assert scored.loc[valid,'prediction'].notna().all() and (scored.loc[valid,'lower_90']<=scored.loc[valid,'lower_80']).all()
    assert (scored.loc[valid,'lower_80']<=scored.loc[valid,'prediction']).all() and (scored.loc[valid,'upper_80']>=scored.loc[valid,'prediction']).all() and (scored.loc[valid,'upper_90']>=scored.loc[valid,'upper_80']).all()
    explanations=[]; examples=[]
    for mode in MODES:
        sample=scored[scored.valuation_mode.eq(mode)].sample(min(5,int(scored.valuation_mode.eq(mode).sum())),random_state=42)
        if len(sample):
            explanation=bundle['models'][mode].explain(sample); explanation['unit_key']=sample.unit_key.to_numpy(); explanation['mode']=mode
            explanations.append(explanation); examples.append(sample)
    pd.concat(explanations).to_csv(out/'explanations.csv',index=False); pd.concat(examples).to_csv(out/'example_valuations.csv',index=False)
    coverage=scored.groupby('valuation_mode').size().to_dict()
    manifest={'source_revision':'399ae1ed70a42d4d851a9fcbce94971aee2c3bfe','code_revision':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'as_of':bundle['as_of'],'training_cutoff':bundle['train_cutoff'],'training_n':len(data[data.valuation_date.le(bundle['train_cutoff'])]),'calibration':prod_cal,'offer_coverage':coverage,'versions':{n:importlib.metadata.version(n) for n in ['pandas','numpy','scikit-learn','xgboost','catboost','joblib']},'sha256':{f.name:hashlib.file_digest(f.open('rb'),'sha256').hexdigest() for f in [data_dir/'transactions.parquet',data_dir/'valuation_scoring.parquet',out/'valuation_model.joblib']}}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2,default=str))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--data',type=Path,required=True); p.add_argument('--out',type=Path,required=True); a=p.parse_args(); main(a.data,a.out)

