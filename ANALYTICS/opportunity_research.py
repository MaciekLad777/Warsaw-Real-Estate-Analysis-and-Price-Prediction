"""Historical and current opportunity ranking experiments."""
import argparse,hashlib,json,subprocess
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from scipy.stats import spearmanr
from .valuation_model import ValuationModel,RECIPES,geo_available
from .valuation_research import score,cutoff,calibrate,predict_window,CAL,TEST,split
from .opportunity_screen import history,screen,shortlist,ranked,score_components,METHODS

REC={mode:next(r for r in RECIPES if r.name==name) for mode,name in [('geo','xgb-trend-deep'),('district','lasso')]}
HIST=['2026-03-15','2026-06-14','2026-09-13','2026-11-15','2026-11-22','2026-11-29','2026-12-06','2026-12-13']
META=['unit_key','developer_key','project','investment','street','building','unit_id','url','snapshot_date','identity_quality','usable_coordinates','location_conflict','reported_status_present','history_weeks','change_1w_pct','change_4w_pct']


def transactions(data):
    raw=pd.read_parquet(data/'transactions.parquet'); raw=raw[raw.strict_eligible].copy(); raw['valuation_date']=pd.to_datetime(raw.deed_date,errors='coerce'); raw=raw[raw.valuation_date.ge('2023-01-01')&raw.district.notna()&geo_available(raw)].copy()
    raw['building_key']=raw.district.astype(str)+'/'+raw.street.fillna('').astype(str)+'/'+raw.building.fillna('').astype(str); raw['block']=(np.floor(raw.longitude*111*np.cos(np.deg2rad(52.23))/2).astype(int).astype(str)+'/'+np.floor(raw.latitude*111/2).astype(int).astype(str))
    return raw


def historical_bundle(data,origin,calibration):
    train=data[data.valuation_date.le(cutoff(origin))]; return {'models':{mode:ValuationModel(recipe,mode).fit(train) for mode,recipe in REC.items()},'calibration':calibration,'districts':sorted(train.district.unique()),'as_of':str(pd.Timestamp(origin).date()),'train_cutoff':str(cutoff(origin).date())}


def screen_week(bundle,offers,features,week,local=True):
    week=pd.Timestamp(week); meta=history(offers,week); subset=features[pd.to_datetime(features.valuation_date).eq(week)].copy(); assert not subset.unit_key.duplicated().any()
    result=score(bundle,subset).merge(meta[META],on='unit_key',how='left',validate='one_to_one'); assert result.developer_key.notna().sum()>0
    return screen(result,local=local)


def ranking_metrics(x,method):
    y=x.truth_discount.ge(.10-1e-10); scores=x[method]; order=x.assign(_score=scores).sort_values(['_score','unit_key'],ascending=[False,True]); result={'n':len(x),'positive_rate':y.mean(),'ap':average_precision_score(y,scores),'spearman':spearmanr(scores,x.truth_discount).statistic}
    for pct in [.01,.10]:
        top=order.head(max(1,int(np.ceil(len(x)*pct)))); hit=top.truth_discount.ge(.10-1e-10); name=str(int(100*pct)); result['precision_top_'+name]=hit.mean();result['recall_top_'+name]=hit.sum()/y.sum()
    return result


def synthetic(data,calibration,out):
    results=[]; thresholds=[]
    for origin,end in TEST:
        _,val=split(data,(origin,end)); val=val[val.market.eq('primary')&val.area_m2.between(15,250)&val.target_price_per_m2.between(5000,100000)].copy(); bundle=historical_bundle(data,origin,calibration)
        base=val.copy(); base['unit_key']=base.transaction_key; base['area_derived']=False; base['source_age_days']=0; base['explicit_apartment']=True; base['latest_price_conflict']=False; base['change_4w_pct']=np.nan
        for mode in ['geo','district']:
            probe=base.copy()
            if mode=='district': probe[['longitude','latitude']]=np.nan
            for scenario in ['independent','composition']:
                for seed in range(5):
                    rng=np.random.default_rng(seed); adjustment=rng.choice([-.20,-.10,0,.10,.25],len(probe),p=[.12,.18,.3,.25,.15])
                    if scenario=='composition': adjustment=np.clip(adjustment+np.where(probe.target_price_per_m2.ge(probe.target_price_per_m2.median()),.05,-.05),-.35,.4)
                    input_frame=probe.copy(); input_frame['observed_asking_price_per_m2']=probe.target_price_per_m2*(1+adjustment);input_frame['observed_asking_price_pln']=input_frame.observed_asking_price_per_m2*input_frame.area_m2
                    ranked_frame=score_components(score(bundle,input_frame)); ranked_frame['truth_discount']=1-ranked_frame.observed_asking_price_per_m2/ranked_frame.target_price_per_m2; ranked_frame=ranked_frame.dropna(subset=METHODS)
                    for method in METHODS: results.append({'origin':origin,'mode':mode,'scenario':scenario,'replicate':seed,'method':method,**ranking_metrics(ranked_frame,method)})
                    truth=ranked_frame.truth_discount.ge(.10-1e-10)
                    for threshold in ['point_gap','conservative_gap','strong_gap']:
                        selected=ranked_frame[threshold].ge(0); thresholds.append({'origin':origin,'mode':mode,'scenario':scenario,'replicate':seed,'threshold':threshold,'selected_n':int(selected.sum()),'coverage':selected.mean(),'precision':truth[selected].mean(),'false_positive_rate':(selected&~truth).sum()/(~truth).sum(),'recall':(selected&truth).sum()/truth.sum(),'mean_actual_discount':ranked_frame.loc[selected,'truth_discount'].mean()})
    pd.DataFrame(results).to_csv(out/'synthetic_ranking.csv',index=False); pd.DataFrame(thresholds).to_csv(out/'synthetic_thresholds.csv',index=False)


def jaccard(a,b):
    a,b=set(a),set(b); return len(a&b)/len(a|b) if a|b else np.nan


def reality(offers,features,data,calibration,out):
    rows=[]; follow=[]; history_lists=[]
    for origin in HIST:
        week=pd.Timestamp(origin); bundle=historical_bundle(data,week,calibration); first=screen_week(bundle,offers,features,week,local=False); second=screen_week(bundle,offers,features,week+pd.Timedelta(days=7),local=False); a=first[first.eligible_priority]; b=second[second.eligible_priority]; common=a.merge(b,on='unit_key',suffixes=('_0','_1')); print('historical screening',origin,len(a),len(b),len(common),flush=True)
        for method in METHODS:
            for k in [20,100]:
                top_a=ranked(a,method).head(k); top_b=ranked(b,method).head(k); continuing=common[['unit_key',method+'_0',method+'_1']]
                ca=continuing.nlargest(k,method+'_0').unit_key; cb=continuing.nlargest(k,method+'_1').unit_key
                rows.append({'origin':origin,'method':method,'k':k,'eligible_origin':len(a),'eligible_next':len(b),'common':len(common),'top_jaccard':jaccard(top_a.unit_key,top_b.unit_key),'common_jaccard':jaccard(ca,cb),'top_still_eligible_share':top_a.unit_key.isin(b.unit_key).mean(),'spearman_continuing':spearmanr(common[method+'_0'],common[method+'_1']).statistic})
            if week+pd.Timedelta(days=28)>pd.to_datetime(offers.week_end).max(): continue
            selected=ranked(a,method).head(100); future=offers[pd.to_datetime(offers.week_end).between(week+pd.Timedelta(days=7),week+pd.Timedelta(days=28))]; available=future[future.unit_key.isin(selected.unit_key)].merge(selected[['unit_key','developer_key','area_m2','observed_asking_price_per_m2']],on='unit_key',suffixes=('_future','_origin')); valid=available.developer_key_future.eq(available.developer_key_origin)&(available.area_m2_future/available.area_m2_origin-1).abs().le(.02); available=available[valid]; ratio=available.price_per_m2/available.observed_asking_price_per_m2
            cut_ids=set(available.loc[ratio.le(.99),'unit_key']); seen=set(available.unit_key)
            follow.append({'origin':origin,'method':method,'n':len(selected),'observed_within_4w':len(seen),'observed_cut_n':len(cut_ids),'absent_n':len(selected)-len(seen),'observed_cut_share':len(cut_ids)/len(selected) if len(selected) else np.nan})
        history_lists.append(shortlist(first).assign(origin=origin))
    pd.DataFrame(rows).to_csv(out/'historical_stability.csv',index=False); pd.DataFrame(follow).to_csv(out/'historical_followup.csv',index=False); pd.concat(history_lists).to_csv(out/'historical_shortlists.csv',index=False)


def sensitivity(latest,out):
    base=latest[latest.eligible_priority]; base_top=ranked(base).head(100); base_list=shortlist(latest); rows=[]
    for name in METHODS:
        ranked_base=ranked(base,name).head(100); rows.append({'scenario':name,'eligible':len(base),'top100_jaccard':jaccard(base_top.unit_key,ranked_base.unit_key),'common_top100_jaccard':jaccard(base_top.unit_key,ranked_base.unit_key),'priority_n':int(latest.tier.isin(['strong_reference_gap','priority_inspection']).sum()),'median_point_gap':ranked_base.point_gap.median(),'median_conservative_gap':ranked_base.conservative_gap.median(),'top100_developers':ranked_base.developer_key.nunique()})
    scenarios={'lower90':base.assign(conservative_gap=base.strong_gap),'fresh_2_days':base[base.source_age_days.le(2)],'observed_area':base[~base.area_derived],'allow_unknown_type':latest[latest.eligible_priority | (latest.valuation_mode.eq('geo')&latest.tier.eq('verify_first')&~latest.explicit_apartment&latest.usable_coordinates&~latest.location_conflict&latest.source_age_days.le(7)&latest.district.notna())],'district_fallback':latest[latest.valuation_mode.eq('district')&latest.tier.ne('excluded')],'remove_largest_developer':base[base.developer_key.ne(base.developer_key.value_counts().index[0])], 'composite_weight_0':score_components(base,0).assign(conservative_gap=lambda x:x.composite),'composite_weight_50':score_components(base,.5).assign(conservative_gap=lambda x:x.composite)}
    for shift in [-.10,-.05,.05,.10]:
        modified=base.copy(); modified['conservative_gap']=1-modified.observed_asking_price_per_m2/(modified.lower_80*(1+shift)); scenarios[f'estimate_shift_{shift:+.0%}']=modified
    for name,frame in scenarios.items():
        ranked_s=ranked(frame).head(100); shared=base[base.unit_key.isin(frame.unit_key)]; common_base=ranked(shared).head(100); common_s=ranked(frame[frame.unit_key.isin(base.unit_key)]).head(100)
        rows.append({'scenario':name,'eligible':len(frame),'top100_jaccard':jaccard(base_top.unit_key,ranked_s.unit_key),'common_top100_jaccard':jaccard(common_base.unit_key,common_s.unit_key),'priority_n':int(frame.conservative_gap.ge(0).sum()) if not name.startswith('composite') else np.nan,'median_point_gap':ranked_s.point_gap.median(),'median_conservative_gap':ranked_s.conservative_gap.median(),'top100_developers':ranked_s.developer_key.nunique()})
    pd.DataFrame(rows).to_csv(out/'ranking_sensitivity.csv',index=False)
    for i,r in base_list.iterrows(): assert r.conservative_gap>=0
    assert base_list.groupby('developer_key').size().max()<=4 if len(base_list) else True
    assert latest.loc[latest.eligible_priority,'lower_90'].le(latest.loc[latest.eligible_priority,'lower_80']).all()
    probe=base.head(20); changed=probe.copy(); changed['observed_asking_price_per_m2']*=1.1; assert (score_components(changed).conservative_gap<=probe.conservative_gap).all()
    filtered=shortlist(latest,max_price=800000,min_area=40,max_area=80); assert filtered.total_price_reference.le(800000).all() and filtered.area_m2.between(40,80).all()
    filtered.to_csv(out/'budget_example.csv',index=False)
    budget_watch=shortlist(latest,max_price=800000,min_area=40,max_area=80,watchlist=True)
    assert budget_watch.total_price_reference.le(800000).all() and budget_watch.area_m2.between(40,80).all()
    budget_watch.to_csv(out/'budget_watchlist.csv',index=False); return base_list


def main(data,model,out,asof):
    out.mkdir(parents=True,exist_ok=True); offers=pd.read_parquet(data/'weekly_offers.parquet'); features=pd.read_parquet(data/'valuation_scoring.parquet'); t=transactions(data)
    calibration={mode:calibrate(pd.concat([predict_window(t,w,recipe,mode) for w in CAL])) for mode,recipe in REC.items()}
    synthetic(t,calibration,out); reality(offers,features,t,calibration,out)
    bundle=joblib.load(model); latest=screen_week(bundle,offers,features,pd.Timestamp(asof),local=False); final=sensitivity(latest,out); latest.to_parquet(out/'all_opportunities.parquet',index=False); final.to_csv(out/'latest_shortlist.csv',index=False)
    # Keep a separate watchlist when the conservative threshold supplies few or no candidates.
    watch=shortlist(latest,watchlist=True); watch.to_csv(out/'latest_watchlist.csv',index=False)
    peer=shortlist(latest,peer_comparison=True); peer.to_csv(out/'peer_comparison_list.csv',index=False)
    assert peer.peer_gap.ge(.10).all(); assert not watch.comparison_profile.duplicated().any(); assert not peer.comparison_profile.duplicated().any()
    explained=pd.concat([final,watch]); ex=pd.DataFrame(columns=['unit_key'])
    if len(explained):
        ex=bundle['models']['geo'].explain(explained); ex['unit_key']=explained.unit_key.to_numpy()
    ex.to_csv(out/'shortlist_explanations.csv',index=False)
    coverage=latest.groupby('tier').size().to_dict(); summary={'as_of':asof,'source_revision':'399ae1ed70a42d4d851a9fcbce94971aee2c3bfe','code_revision':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'valuation_model_sha256':hashlib.file_digest(model.open('rb'),'sha256').hexdigest(),'observed_candidates':len(latest),'eligible_priority':int(latest.eligible_priority.sum()),'tier_counts':coverage,'shortlist_count':len(final),'peer_comparison_count':len(peer),'peer_comparison_candidates':int((latest.eligible_priority&latest.peer_gap.ge(.10)).sum()),'watchlist_count':len(watch),'watchlist_developers':watch.developer_key.nunique(),'watchlist_districts':watch.district.nunique(),'shortlist_developers':final.developer_key.nunique(),'shortlist_districts':final.district.nunique(),'synthetic_research_only':True,'availability_unverified':True}
    (out/'summary.json').write_text(json.dumps(summary,indent=2)); print(json.dumps(summary,indent=2),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--data',type=Path,required=True); p.add_argument('--model',type=Path,required=True); p.add_argument('--out',type=Path,required=True); p.add_argument('--as-of',required=True); a=p.parse_args(); main(a.data,a.model,a.out,a.as_of)


