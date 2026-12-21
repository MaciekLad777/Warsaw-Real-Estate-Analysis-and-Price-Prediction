"""Audit replay of recorded-repricing probabilities and exact-calendar market outlook."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
from .repricing_model import prepare_panel,label_panel
from .repricing_research import metrics,bootstrap,DEV,TEST
from .prediction_validation import reliability_bins,observation_summary,cohorts
from .market_outlook import forecast_frame,forecast,metrics as outlook_metrics,block_boot,METHODS

ADAPTIVE=[(method,weeks) for method in ('global','developer') for weeks in (None,8,16)]
AUDIT_METHODS=METHODS+['half-drift','median-drift','recent13-drift']


def adaptive_name(method,weeks):
    return f'rolling-{method}-'+('expanding' if weeks is None else str(weeks)+'w')


def adaptive_prediction(panel,test,origin,method,weeks):
    train=panel[panel.label_available_date.lt(origin)&panel.label.notna()]
    recent=train if weeks is None else train[train.label_available_date.ge(origin-pd.Timedelta(weeks=weeks))]
    if recent.empty: raise ValueError('No mature adaptive training observations')
    rate=recent.label.mean()
    if method=='global': return np.full(len(test),rate)
    grouped=recent.groupby('developer_key').label.agg(['sum','size'])
    prior=(grouped['sum']+100*rate)/(grouped['size']+100)
    return test.developer_key.map(prior).fillna(rate).to_numpy()


def adaptive_scores(panel,origins):
    rows=[]
    for origin in sorted(pd.to_datetime(origins)):
        test=panel[panel.week_end.eq(origin)&panel.label.notna()]
        x=test[['unit_key','week_end','developer_key','label']].copy()
        for method,weeks in ADAPTIVE:
            x[adaptive_name(method,weeks)]=adaptive_prediction(panel,test,origin,method,weeks)
        rows.append(x)
    return pd.concat(rows,ignore_index=True)


def repricing(data,index,prior,out):
    panel=label_panel(prepare_panel(pd.read_parquet(data/'weekly_offers.parquet'),pd.read_csv(index)),'2026-12-20')
    dev_origins=panel.loc[panel.label.notna()&pd.concat([panel.week_end.between(*window) for window in DEV],axis=1).any(axis=1),'week_end'].unique()
    dev=adaptive_scores(panel,dev_origins); names=[adaptive_name(*r) for r in ADAPTIVE]
    development=pd.DataFrame([{'model':name,'week':str(week.date()),**metrics(g.label,g[name])}
                    for week,g in dev.groupby('week_end') for name in names])
    development.to_csv(out/'adaptive_development.csv',index=False)
    selected=development.groupby('model').brier.mean().idxmin()
    rank_candidate=development.groupby('model').ap.mean().idxmax()
    old=pd.read_parquet(prior).copy(); old.week_end=pd.to_datetime(old.week_end)
    test=adaptive_scores(panel,old.week_end.unique())
    new=panel[['unit_key','week_end','label','followup_state','distinct_followup_snapshots','full_distinct_followup']]
    # Verify original recorded target remains exactly unchanged.
    joined=old.merge(new,on=['unit_key','week_end'],suffixes=('','_new'),validate='one_to_one')
    assert len(joined)==len(old) and joined.label.eq(joined.label_new).all()
    scores=joined.merge(test.drop(columns=['label','developer_key']),on=['unit_key','week_end'],validate='one_to_one')
    assert len(scores)==len(old)
    fixed=['global-rate','developer-prior','selected_calibrated','challenger_calibrated']
    methods=fixed+names
    evidence=[]; weekly=[]; reliability=[]; observation=[]; legacy=[]
    for key,part in [('all',scores),*[(str(w.date()),g) for w,g in scores.groupby('week_end')]]:
        observation.append({'week':key,**observation_summary(part),
                            'old_full_weeks':int(part.followup_state.eq('complete').sum())})
        for label,g in cohorts(part).items():
            if not len(g):continue
            for name in methods:
                row={'week':key,'cohort':label,'model':name,**metrics(g.label,g[name])}
                if key=='all': evidence.append(row)
                else: weekly.append(row)
        if key=='all':
            for name in methods:
                reliability.extend({'model':name,**r} for r in reliability_bins(part.label,part[name]))
                order=np.argsort(-part[name].to_numpy(),kind='stable')[:int(np.ceil(len(part)*.1))]
                legacy.append({'model':name,'order_dependent_precision':float(part.label.iloc[order].mean()),**metrics(part.label,part[name])})
    pd.DataFrame(evidence).to_csv(out/'repricing_corrected_metrics.csv',index=False)
    pd.DataFrame(weekly).to_csv(out/'repricing_weekly_metrics.csv',index=False)
    pd.DataFrame(reliability).to_csv(out/'repricing_reliability.csv',index=False)
    pd.DataFrame(observation).to_csv(out/'repricing_observability.csv',index=False)
    pd.DataFrame(legacy).to_csv(out/'repricing_tie_audit.csv',index=False)
    scores.to_parquet(out/'repricing_audit_predictions.parquet',index=False)
    # Paired error by developer plus nonoverlapping origin phases.
    intervals=[{'model':name,**bootstrap(scores.label.to_numpy(),scores[name].to_numpy(),scores['developer-prior'].to_numpy(),scores.developer_key)}
               for name in dict.fromkeys(['selected_calibrated','challenger_calibrated',selected,rank_candidate])]
    pd.DataFrame(intervals).to_csv(out/'repricing_paired_bootstrap.csv',index=False)
    phases=[]; anchor=scores.week_end.min()
    for phase in range(4):
        g=scores[((scores.week_end-anchor).dt.days//7)%4==phase]
        for name in dict.fromkeys(['developer-prior','selected_calibrated','challenger_calibrated',selected,rank_candidate]):
            phases.append({'phase':phase,'origins':g.week_end.nunique(),'model':name,**metrics(g.label,g[name])})
    pd.DataFrame(phases).to_csv(out/'repricing_disjoint_phases.csv',index=False)
    metric_table=pd.DataFrame(evidence)
    base=metric_table[(metric_table.cohort=='recorded_all')&metric_table.model.eq('developer-prior')].iloc[0]
    gate={}
    for name in dict.fromkeys(['selected_calibrated','challenger_calibrated',selected,rank_candidate]):
        row=metric_table[(metric_table.cohort=='recorded_all')&metric_table.model.eq(name)].iloc[0]
        paired=next(r for r in intervals if r['model']==name)
        gate[name]={'brier_improvement':bool(row.brier<base.brier),'ap_improvement':bool(row.ap>base.ap),
                    'top_decile_lift':bool(row.top_decile_lift>=1.5),
                    'calibration':bool(abs(row.mean_prediction-row.event_rate)<=.01),
                    'cluster_interval':bool(paired['ci_high']<0)}
    return {'adaptive_candidate':selected,'adaptive_rank_candidate':rank_candidate,'test_n':len(scores),'events':int(scores.label.sum()),'status':'research_only',
            'gates_vs_developer_prior':gate,'observation':observation[0]}


def matched(frame,methods):
    valid=frame[frame.actual.notna()&frame.prediction.notna()]
    support=valid.groupby('origin').method.nunique()
    return valid[valid.origin.isin(support[support.eq(len(methods))].index)]


def phase_metrics(pair,h,anchor):
    rows=[]
    for phase in range(h):
        part=pair[((pair.origin-anchor).dt.days//7)%h==phase]
        if part.empty: continue
        err=(part.prediction-part.actual).abs().mean(); baseline=part.actual.abs().mean()
        rows.append({'horizon':h,'phase':phase,'n':len(part),'mae_pp':float(err),'flat_mae_pp':float(baseline),
                     'skill':float(1-err/baseline) if baseline>0 else np.nan})
    return rows


def outlook(index,out):
    source=pd.read_csv(index); rows=[]; phases=[]; results=[]; forecasts=[]
    previous={4:'mean-drift',8:'ar1'}
    for h in (4,8):
        w=forecast_frame(source,h); f=[]
        for i in range(20,len(w)):
            for method in AUDIT_METHODS:
                f.append({'horizon':h,'origin':w.week_end.iloc[i],'target_date':w.week_end.iloc[i]+pd.Timedelta(weeks=h),
                          'method':method,'prediction':forecast(w,i,h,method),'actual':w.target.iloc[i]})
        f=pd.DataFrame(f)
        for method,g in f.groupby('method'):
            for i,r in g.iterrows():
                prior=g[g.target_date.le(r.origin)&g.actual.notna()&g.prediction.notna()]
                residual=np.sort((prior.actual-prior.prediction).abs().to_numpy())
                for level in (.8,.9):
                    suffix=int(level*100)
                    q=residual[min(len(residual)-1,int(np.ceil((len(residual)+1)*level))-1)] if len(residual)>=10 else np.nan
                    f.loc[i,f'lower_{suffix}']=r.prediction-q; f.loc[i,f'upper_{suffix}']=r.prediction+q
        dev=matched(f[f.origin.between('2026-03-15','2026-06-28')],AUDIT_METHODS)
        test=matched(f[f.origin.ge('2026-08-30')],AUDIT_METHODS)
        rank=dev[dev.method.ne('no-change')].assign(error=lambda x:(x.prediction-x.actual).abs()).groupby('method').error.mean()
        chosen=rank.idxmin()
        for split,cohort in [('development',dev),('retrospective_test',test)]:
            for method,g in cohort.groupby('method'):
                row={'horizon':h,'split':split,'method':method,**outlook_metrics(g)}
                for level in (80,90):
                    valid=g[f'lower_{level}'].notna()
                    row[f'coverage_{level}']=g.loc[valid,'actual'].between(g.loc[valid,f'lower_{level}'],g.loc[valid,f'upper_{level}']).mean()
                    row[f'interval_n_{level}']=int(valid.sum())
                rows.append(row)
        for method in dict.fromkeys([previous[h],chosen]):
            paired=test[test.method.eq(method)].sort_values('origin')
            anchor=test.origin.min()
            phase=phase_metrics(paired,h,anchor)
            phases.extend({'method':method,**r} for r in phase)
            mae=outlook_metrics(paired)['mae_pp']; flat=paired.actual.abs().mean(); skill=1-mae/flat
            ci=block_boot(paired,h); supported=[r for r in phase if r['n']>=3]
            results.append({'horizon':h,'method':method,'is_additional_candidate':method==chosen,'n':len(paired),
                            'mae_pp':mae,'flat_mae_pp':float(flat),'skill':float(skill),'paired_ci_pp':ci,
                            'phase_counts':[r['n'] for r in phase],'supported_phase_count':len(supported),
                            'phase_gate':bool(supported and all(r['skill']>0 for r in supported)),
                            'gates':{'min_disjoint_horizons':bool(max(r['n'] for r in phase)>=3),'mae_skill':bool(skill>=.1),
                                     'negative_paired_interval':bool(ci[1]<0),'consistent_supported_phases':bool(supported and all(r['skill']>0 for r in supported))},
                            'status':'research_only'})
        forecasts.append(f)
    pd.DataFrame(rows).to_csv(out/'outlook_matched_metrics.csv',index=False)
    pd.DataFrame(phases).to_csv(out/'outlook_disjoint_phases.csv',index=False)
    pd.concat(forecasts).to_csv(out/'outlook_forecast_replay.csv',index=False)
    return results

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('data','index','prior','out'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    result={'repricing':repricing(a.data,a.index,a.prior,a.out),'outlook':outlook(a.index,a.out)}
    (a.out/'summary.json').write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf-8')
    print(json.dumps(result,indent=2),flush=True)
