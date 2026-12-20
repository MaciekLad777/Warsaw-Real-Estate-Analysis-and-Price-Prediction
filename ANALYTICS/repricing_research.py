"""Frozen chronological experiments for weekly price reduction probabilities."""
import argparse,json,hashlib,subprocess
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score,roc_auc_score,brier_score_loss,log_loss
from .repricing_model import CutModel,RECIPES,prepare_panel,label_panel,calibrate,calibrated

DEV=[('2026-03-01','2026-04-19'),('2026-05-03','2026-06-21')]
CAL=('2026-08-02','2026-09-06'); TEST=('2026-10-11','2026-11-22')


def split(p,window):
    start,end=map(pd.Timestamp,window)
    train=p[p.label_available_date.lt(start)&p.label.notna()]; val=p[p.week_end.between(start,end)&p.label.notna()]
    assert train.label_available_date.max()<val.week_end.min()
    return train,val


def metrics(y,p):
    y=np.asarray(y,dtype=int); p=np.asarray(p); order=np.argsort(-p,kind='stable')[:max(1,int(np.ceil(len(y)*.1)))]; rate=y.mean(); precision=y[order].mean()
    return {'n':len(y),'events':int(y.sum()),'event_rate':rate,'mean_prediction':p.mean(),'brier':brier_score_loss(y,p),'ap':average_precision_score(y,p) if y.sum() else np.nan,'roc_auc':roc_auc_score(y,p) if 0<rate<1 else np.nan,'log_loss':log_loss(y,p,labels=[0,1]),'top_decile_precision':precision,'top_decile_lift':precision/rate if rate else np.nan,'top_decile_recall':y[order].sum()/y.sum() if y.sum() else np.nan}


def bootstrap(y,p,baseline,groups):
    delta=(p-y)**2-(baseline-y)**2; ids,unique=pd.factorize(groups,sort=True); counts=np.bincount(ids); sums=np.bincount(ids,weights=delta); rng=np.random.default_rng(42); ix=rng.integers(0,len(unique),(1000,len(unique))); draws=sums[ix].sum(axis=1)/counts[ix].sum(axis=1)
    return {'difference':float(delta.mean()),'ci_low':float(np.quantile(draws,.025)),'ci_high':float(np.quantile(draws,.975)),'clusters':len(unique)}


def run(p,out,asof):
    p=p[p.week_end.ge('2025-09-14')].copy(); ready=p[p.label.notna()]
    audit=ready.groupby(['week_end','followup_state']).agg(n=('label','size'),events=('label','sum'),cuts_05=('cut_05','sum'),cuts_2=('cut_2','sum')).reset_index(); audit.to_csv(out/'label_audit.csv',index=False)
    scores=[]; fold_rows=[]
    for window in DEV:
        train,val=split(p,window); fold_rows.append({'origin':window[0],'end':window[1],'train_n':len(train),'train_events':int(train.label.sum()),'validation_n':len(val),'validation_events':int(val.label.sum()),'train_last_label_date':str(train.label_available_date.max().date())})
        for recipe in RECIPES:
            model=CutModel(recipe).fit(train); pred=model.predict(val); frame=val[['week_end','label']].assign(pred=pred)
            for week,g in frame.groupby('week_end'): scores.append({'recipe':recipe.name,'origin':window[0],'week_end':week,**metrics(g.label,g.pred)})
            print('development',window[0],recipe.name,metrics(val.label,pred),flush=True)
    dev=pd.DataFrame(scores); dev.to_csv(out/'development.csv',index=False); ranking=dev.groupby('recipe').brier.mean(); chosen=next(r for r in RECIPES if ranking[r.name]<=ranking.min()*1.01)
    train,cal=split(p,CAL); cal_model=CutModel(chosen).fit(train); cal_raw=cal_model.predict(cal); calibration=calibrate(cal_raw,cal.label.astype(int))
    # Exploratory ranking challenger selected on development AP after the original release gate failed.
    challenger_name=dev[~dev.recipe.isin(['global-rate','developer-prior'])].groupby('recipe').ap.mean().idxmax()
    challenger=next(r for r in RECIPES if r.name==challenger_name)
    challenger_cal_raw=CutModel(challenger).fit(train).predict(cal)
    challenger_cal=calibrate(challenger_cal_raw,cal.label.astype(int))
    train,test=split(p,TEST); models={r.name:CutModel(r).fit(train) for r in [RECIPES[0],RECIPES[1],chosen]}; result=test[['unit_key','developer_key','week_end','district','label','followup_state','strict_observable','price_per_m2','area_m2','explicit_apartment','area_derived']].copy()
    for name in ['global-rate','developer-prior']:
        result[name]=models[name].predict(test)
    result['selected_raw']=models[chosen.name].predict(test); result['selected_calibrated']=calibrated(calibration,result.selected_raw.to_numpy())
    research_model=CutModel(challenger).fit(train); result['challenger_raw']=research_model.predict(test); result['challenger_calibrated']=calibrated(challenger_cal,result.challenger_raw.to_numpy())
    result['unseen_unit']=~test.unit_key.isin(models[chosen.name].known_units); result['unseen_developer']=~test.developer_key.isin(models[chosen.name].known_developers)
    names=['global-rate','developer-prior','selected_raw','selected_calibrated','challenger_raw','challenger_calibrated']; overall=[]; subgroup=[]; reliability=[]
    for name in names:
        overall.append({'model':name,**metrics(result.label,result[name])})
        for dim in ['week_end','followup_state','strict_observable','district','unseen_unit','unseen_developer']:
            for value,g in result.groupby(dim):
                if len(g)>=20: subgroup.append({'model':name,'dimension':dim,'group':str(value),**metrics(g.label,g[name])})
        tmp=result.assign(bin=pd.qcut(result[name].rank(method='first'),10,labels=False));
        for b,g in tmp.groupby('bin'): reliability.append({'model':name,'bin':b,'n':len(g),'predicted':g[name].mean(),'observed':g.label.mean()})
    overall=pd.DataFrame(overall); overall.to_csv(out/'holdout_metrics.csv',index=False); pd.DataFrame(subgroup).to_csv(out/'holdout_subgroups.csv',index=False); pd.DataFrame(reliability).to_csv(out/'reliability.csv',index=False)
    baseline=overall[overall.model.isin(names[:2])].sort_values('brier').iloc[0]; selected=overall[overall.model.eq('selected_calibrated')].iloc[0]; boot=bootstrap(result.label.to_numpy(),result.selected_calibrated.to_numpy(),result[baseline.model].to_numpy(),result.developer_key)
    gates={'brier_improvement':bool(selected.brier<baseline.brier),'ap_improvement':bool(selected.ap>overall[overall.model.isin(names[:2])].ap.max()),'top_decile_lift':bool(selected.top_decile_lift>=1.5),'calibration':bool(abs(selected.mean_prediction-selected.event_rate)<=.01),'cluster_interval':bool(boot['ci_high']<0)}
    status='validated' if all(gates.values()) else 'research_only'
    result.to_parquet(out/'holdout_predictions.parquet',index=False); pd.DataFrame(fold_rows).to_csv(out/'folds.csv',index=False)
    # Deployment fit uses all matured labels; update calibration only with out-of-time raw predictions.
    prod=CutModel(chosen).fit(ready); deploy_cal=calibrate(np.r_[cal_raw,result.selected_raw],np.r_[cal.label,result.label].astype(int)); bundle={'model':prod,'calibration':deploy_cal,'recipe':chosen.name,'status':status,'as_of':asof,'label_cutoff':str(ready.week_end.max().date()),'challenger':CutModel(challenger).fit(ready),'challenger_calibration':calibrate(np.r_[challenger_cal_raw,result.challenger_raw],np.r_[cal.label,result.label].astype(int)),'developer_prior':CutModel(RECIPES[1]).fit(ready)}
    joblib.dump(bundle,out/'repricing_model.joblib',compress=3); loaded=joblib.load(out/'repricing_model.joblib'); now=p[p.week_end.eq(p.week_end.max())].copy(); predictions=calibrated(loaded['calibration'],loaded['model'].predict(now)); np.testing.assert_allclose(predictions,calibrated(deploy_cal,prod.predict(now)))
    scored=now[['unit_key','week_end','district','price_per_m2','area_m2','source_age_days','explicit_apartment','area_derived','observations_to_date']].copy(); scored['research_probability']=predictions; scored['publication_status']=status; scored['published_probability']=predictions if status=='validated' else np.nan
    scored['challenger_research_probability']=calibrated(loaded['challenger_calibration'],loaded['challenger'].predict(now)); scored['developer_prior_research_probability']=loaded['developer_prior'].predict(now)
    scored.to_parquet(out/'latest_repricing_scores.parquet',index=False); scored.sort_values('challenger_research_probability',ascending=False).head(30).to_csv(out/'example_scores.csv',index=False)
    summary={'selected_recipe':chosen.name,'exploratory_ranking_challenger':challenger.name,'challenger_status':'research_only_reused_holdout','status':status,'gates':gates,'paired_bootstrap':boot,'benchmark':baseline.model,'brier_skill':float(1-selected.brier/baseline.brier),'train_mature_n':len(ready),'train_events':int(ready.label.sum()),'latest_scored':len(scored),'calibration_n':len(cal),'calibration_events':int(cal.label.sum()),'test_n':len(test),'test_events':int(test.label.sum()),'source_revision':'399ae1ed70a42d4d851a9fcbce94971aee2c3bfe','code_revision':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'cutoff':asof,'model_sha256':hashlib.file_digest((out/'repricing_model.joblib').open('rb'),'sha256').hexdigest()}
    (out/'summary.json').write_text(json.dumps(summary,indent=2)); print(json.dumps(summary,indent=2),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--data',type=Path,required=True); parser.add_argument('--index',type=Path,required=True); parser.add_argument('--out',type=Path,required=True); parser.add_argument('--as-of',required=True); a=parser.parse_args(); a.out.mkdir(parents=True,exist_ok=True)
    raw=pd.read_parquet(a.data/'weekly_offers.parquet'); raw=raw[pd.to_datetime(raw.week_end).le(pd.Timestamp(a.as_of))]; index=pd.read_csv(a.index); panel=label_panel(prepare_panel(raw,index),a.as_of); run(panel,a.out,a.as_of)

