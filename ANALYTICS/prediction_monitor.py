"""Mature release-locked prediction vintages, with recovery after a skipped publication."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

from .prediction_validation import cohorts, observation_summary
from .repricing_research import metrics
from .market_outlook import forecast_frame


def archived_evaluations(history, filename):
    records=[]
    for path in sorted(history.glob('*/'+filename)):
        loaded=json.loads(path.read_text(encoding='utf-8'))
        # Old repricing files use a single object, outlook uses a list.
        if isinstance(loaded,dict):
            entries=loaded.get('evaluations',[])
        else:
            entries=loaded
        records.extend(entries)
    return records


def previous_legacy_origins(history):
    origins=set()
    for path in history.glob('*/matured_repricing.json'):
        data=json.loads(path.read_text(encoding='utf-8'))
        if isinstance(data,dict) and data.get('origin') and data.get('matured_matches'):
            origins.add(data['origin'])
    return origins


def evaluate_repricing(previous,labels,origin,evaluated_at,source_revision):
    """Match original unit identity and stable origin observation before scoring labels."""
    keys=['unit_key','developer_key','week_end']
    origin_metadata=['area_m2','price_per_m2','snapshot_date']
    available=[col for col in origin_metadata if col in previous]
    evaluation_columns=keys+available+['label','full_distinct_followup','distinct_followup_snapshots']
    observed=labels[labels.week_end.eq(pd.Timestamp(origin))][evaluation_columns]
    joined=previous.merge(observed,on=keys,how='left',suffixes=('','_current'),validate='one_to_one')
    stable=joined.label.notna()
    for col in available:
        if col=='snapshot_date':
            stable &= pd.to_datetime(joined[col]).eq(pd.to_datetime(joined[col+'_current']))
        else:
            stable &= np.isclose(joined[col],joined[col+'_current'],rtol=1e-8,atol=1e-6,equal_nan=False)
    matched=joined[stable].copy()
    observed_n=len(matched); n=len(previous)
    record={'origin':str(pd.Timestamp(origin).date()),'target':str((pd.Timestamp(origin)+pd.Timedelta(days=28)).date()),
            'evaluated_at':str(pd.Timestamp(evaluated_at).date()),'source_revision':source_revision,
            'scored_n':n,'matched_n':observed_n,'unmatched_or_revised_n':n-observed_n,
            'origin_matching':'identity_and_original_observation' if len(available)==3 else 'identity_only_legacy',
            'status':'evaluated' if observed_n else 'awaiting_matching_origin'}
    summary=observation_summary(matched)
    record['observability']={**summary,'recorded_rate_all_scored':summary['recorded_events']/n if n else None,
                             'upper_bound_all_scored':(summary['recorded_events']+summary['unresolved']+n-observed_n)/n if n else None}
    record['metrics']={}
    for cohort,frame in cohorts(matched).items():
        if frame.empty: continue
        record['metrics'][cohort]={name:metrics(frame.label,frame[name]) for name in ['selected','challenger','developer_prior','adaptive','adaptive_rank']
                                  if name in frame and frame[name].notna().all()}
    return record


def mature_repricing(history,labels,week,source_revision):
    existing=archived_evaluations(history,'matured_repricing.json')
    done={x['origin'] for x in existing if x.get('status')=='evaluated'}|previous_legacy_origins(history)
    rows=[]
    for path in sorted(history.glob('*/repricing.parquet')):
        origin=pd.Timestamp(path.parent.name)
        if origin+pd.Timedelta(days=28)>week or path.parent.name in done: continue
        stored=pd.read_parquet(path)
        # Existing files were saved before labels; the stored week is authoritative.
        if not pd.to_datetime(stored.week_end).eq(origin).all(): raise ValueError('Stored repricing origin mismatch')
        result=evaluate_repricing(stored,labels,origin,week,source_revision)
        meta=path.parent/'repricing_metadata.json'
        result['model_sha256']=json.loads(meta.read_text())['model_sha256'] if meta.exists() else 'legacy_unrecorded'
        if meta.exists():
            metadata=json.loads(meta.read_text())
            result['adaptive_recipe']=metadata.get('adaptive_recipe')
            result['adaptive_rank_recipe']=metadata.get('adaptive_rank_recipe')
        rows.append(result)
    return rows,existing


def mature_outlook(history,index,week,source_revision):
    existing=archived_evaluations(history,'matured_outlook.json')
    # Legacy records already evaluated their original recipe; keep their evidence.
    done={(x['origin'],int(x['horizon']),x.get('recipe')) for x in existing
          if x.get('status') in ('evaluated','origin_forecast_unavailable') or ('status' not in x and x.get('absolute_error_pp') is not None)}
    frames={h:forecast_frame(index,h).set_index('week_end') for h in (4,8)}
    rows=[]
    for path in sorted(history.glob('*/outlook.json')):
        for stored in json.loads(path.read_text(encoding='utf-8')):
            origin=pd.Timestamp(stored['origin']); h=int(stored['horizon']); target=origin+pd.Timedelta(weeks=h)
            if target>week or (str(origin.date()),h,stored['recipe']) in done: continue
            if 'target_date' in stored and pd.Timestamp(stored['target_date'])!=target:
                raise ValueError('Stored outlook horizon mismatch')
            w=frames[h]; row=w.loc[origin] if origin in w.index else None
            actual=None if row is None or pd.isna(row.target) else float(row.target)
            pred=stored.get('research_prediction_pct')
            status='origin_forecast_unavailable' if pred is None else 'evaluated' if actual is not None else 'unavailable_supported_outcome'
            current_origin=None if row is None or pd.isna(row.published_index) else float(row.published_index)
            rows.append({'origin':str(origin.date()),'target':str(target.date()),'evaluated_at':str(pd.Timestamp(week).date()),
                         'source_revision':source_revision,'horizon':h,'recipe':stored['recipe'],'status':status,
                         'actual_current_vintage_pct':actual,'original_origin_index':stored.get('origin_index'),
                         'recalculated_origin_index':current_origin,'original_origin_segment':stored.get('origin_segment'),
                         'recalculated_origin_segment':None if row is None or pd.isna(row.segment) else int(row.segment),
                         'research_prediction_pct':pred,
                         'absolute_error_pp':abs(pred-actual) if status=='evaluated' else None,
                         'flat_absolute_error_pp':abs(actual) if actual is not None else None})
    return rows,existing


def nonoverlapping_count(origins,horizon):
    count=0; next_start=None
    for origin in sorted(pd.to_datetime(origins).unique()):
        if next_start is None or pd.Timestamp(origin)>=next_start:
            count+=1
            next_start=pd.Timestamp(origin)+pd.Timedelta(weeks=horizon)
    return count


def prospective_summary(repricing,outlook):
    """Aggregate only corrected, supported prospective release-vintage evaluations."""
    reprice=[]
    for row in repricing:
        if row.get('status')!='evaluated': continue
        for model,value in row['metrics'].get('recorded_all',{}).items():
            release=row.get('model_sha256')
            if model=='adaptive': release=row.get('adaptive_recipe')
            if model=='adaptive_rank': release=row.get('adaptive_rank_recipe')
            reprice.append({'origin':row['origin'],'model':model,'release':release,**value})
    repricing_summary=[]
    if reprice:
        frame=pd.DataFrame(reprice)
        for (model,release),g in frame.groupby(['model','release'],dropna=False):
            repricing_summary.append({'model':model,'release':release,'origins':g.origin.nunique(),'n_origin_rows':int(g.n.sum()),
                                      'events':int(g.events.sum()),'mean_week_brier':float(g.brier.mean()),
                                      'mean_week_ap':float(g.ap.mean()),'mean_week_top_decile_precision':float(g.top_decile_precision.mean())})
    forecasts=[]
    if outlook:
        eligible=[r for r in outlook if r.get('status')=='evaluated']
        if eligible:
            df=pd.DataFrame(eligible);df['origin']=pd.to_datetime(df.origin)
            for (h,recipe),g in df.groupby(['horizon','recipe']):
                g=g.sort_values('origin').drop_duplicates('origin',keep='first')
                disjoint=nonoverlapping_count(g.origin,int(h))
                benchmark=float(g.flat_absolute_error_pp.mean()); error=float(g.absolute_error_pp.mean())
                forecasts.append({'horizon':int(h),'recipe':recipe,'origins':len(g),'max_disjoint_origins':disjoint,
                                  'mae_pp':error,'flat_mae_pp':benchmark,'skill':1-error/benchmark if benchmark else None})
    return {'repricing':repricing_summary,'outlook':forecasts,'publication_status':'research_only',
            'note':'Repeated unit-weeks and overlapping horizons remain dependent; no prospective promotion is automatic.'}
