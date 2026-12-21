"""Weekly valuation quality monitoring, separated from offer-price comparisons."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

FEATURES = ['area_m2','centre_distance_km','metro_distance_km','train_distance_km',
            'tram_distance_km','bus_distance_km','mall_distance_km']
CATEGORIES = ['district','valuation_mode','area_derived']
MIN_MONTH_N = 300
MIN_DISTRICT_N = 100
REVIEW_AGE_DAYS = 90
NEW_MONTHS = 3
PSI_ALERT = .25
HOLDOUT = {'geo/primary':2209.132048797981, 'geo/secondary':2387.452281253138,
           'district/primary':2513.123233626643}


def deed_population(raw):
    """Same strict geographic deed population as the original valuation study."""
    data=raw[raw.strict_eligible & raw.district.notna() &
             raw[['longitude','latitude',*FEATURES[1:]]].notna().all(axis=1)].copy()
    data['valuation_date']=pd.to_datetime(data.deed_date,errors='coerce')
    data=data[data.valuation_date.ge('2023-01-01') & data.market.isin(['primary','secondary']) &
              data.target_price_per_m2.gt(0)]
    if not data.transaction_key.is_unique:
        raise ValueError('Duplicate transaction identity in valuation population')
    return data


def distribution(frame,reference=None):
    """Fixed reference bins, explicit missing/other categories, count-level evidence."""
    result={}
    for col in FEATURES:
        values=pd.to_numeric(frame[col],errors='coerce').replace([np.inf,-np.inf],np.nan)
        if reference is None:
            edges=np.unique(values.dropna().quantile([.1,.2,.3,.4,.5,.6,.7,.8,.9]).dropna()).tolist()
        else:
            edges=reference[col]['edges']
        counts=np.bincount(np.searchsorted(edges,values.dropna(),side='right'),minlength=len(edges)+1)
        result[col]={'edges':edges,'counts':[int(n) for n in counts]+[int(values.isna().sum())]}
    for col in CATEGORIES:
        values=frame[col].astype('string').fillna('__missing__')
        keys=sorted(values.unique().tolist()) if reference is None else reference[col]['keys']
        counts=values.value_counts().reindex(keys,fill_value=0)
        result[col]={'keys':keys,'counts':[int(n) for n in counts]+[int((~values.isin(keys)).sum())]}
    return result


def population_stability(reference,current):
    """PSI with a half-observation pseudocount in each fixed bin."""
    a=np.asarray(reference,dtype=float)+.5
    b=np.asarray(current,dtype=float)+.5
    p=a/a.sum(); q=b/b.sum()
    return float(np.sum((q-p)*np.log(q/p)))


def score_health(result,reference=None):
    n=len(result)
    if n==0:
        raise ValueError('No current offers to monitor')
    counts=result.valuation_mode.value_counts().to_dict()
    snapshot={'n':n,'geo_share':float(result.valuation_mode.eq('geo').mean()),
              'estimated_share':float(result.valuation_mode.ne('unavailable').mean()),
              'derived_area_share':float(result.area_derived.mean()),
              'mode_counts':{k:int(v) for k,v in counts.items()}}
    snapshot['distribution']=distribution(result,reference['distribution'] if reference else None)
    snapshot['drift']={}
    snapshot['flags']=[]
    if reference and n>=500 and reference['n']>=500:
        snapshot['drift']={k:population_stability(reference['distribution'][k]['counts'],v['counts'])
                           for k,v in snapshot['distribution'].items()}
        snapshot['flags']=[f'psi:{k}' for k,v in snapshot['drift'].items() if v>=PSI_ALERT]
        for col in ('geo_share','estimated_share'):
            if reference[col]-snapshot[col]>=.05:
                snapshot['flags'].append(f'coverage_drop:{col}')
        if snapshot['derived_area_share']-reference['derived_area_share']>=.05:
            snapshot['flags'].append('derived_area_increase')
    return snapshot


def metrics(rows):
    actual=rows.target_price_per_m2.to_numpy(dtype=float)
    pred=rows.prediction.to_numpy(dtype=float)
    if len(actual)==0 or not np.isfinite(actual).all() or not np.isfinite(pred).all() or (actual<=0).any() or (pred<=0).any():
        raise ValueError('Invalid evaluation rows')
    error=pred-actual
    result={'n':len(rows),'mae_pln_m2':float(np.abs(error).mean()),
            'median_ape_pct':float(100*np.median(np.abs(error)/actual)),
            'median_bias_pct':float(100*np.median(error/actual)),
            'signed_bias_pln_m2':float(error.mean())}
    for level in ('80','90'):
        lower=rows['lower_'+level]; upper=rows['upper_'+level]
        result['coverage_'+level]=float(rows.target_price_per_m2.between(lower,upper).mean())
        result['width_'+level]=float((upper-lower).mean())
    return result


def quality_flags(values,segment,min_n=MIN_MONTH_N):
    if values['n']<min_n:
        return []
    flags=[]
    if values['mae_pln_m2']>1.25*HOLDOUT[segment]: flags.append('mae_increase')
    if abs(values['median_bias_pct'])>5: flags.append('systematic_bias')
    if values['coverage_80']<.75: flags.append('undercoverage_80')
    if values['coverage_90']<.85: flags.append('undercoverage_90')
    return flags


def cohort_metrics(predictions):
    """Disjoint full-month, mode/market cohorts; separate smaller district diagnostics."""
    rows=[]
    for (month,mode,market), group in predictions.groupby(['month','mode','market']):
        segment=f'{mode}/{market}'
        values=metrics(group)
        rows.append({'month':str(month),'segment':segment,'district':None,**values,
                     'supported':values['n']>=MIN_MONTH_N,'flags':quality_flags(values,segment)})
        for district,part in group.groupby('district'):
            values=metrics(part)
            # District MAE flags are intentionally omitted: pooled market MAE is not a district benchmark.
            flags=quality_flags(values,segment,MIN_DISTRICT_N)
            rows.append({'month':str(month),'segment':segment,'district':str(district),**values,
                         'supported':values['n']>=MIN_DISTRICT_N,'flags':[x for x in flags if x!='mae_increase']})
    return rows


def persistent_flags(rows):
    events=[]
    for segment in HOLDOUT:
        group=sorted((r for r in rows if r['district'] is None and r['segment']==segment),key=lambda r:r['month'])
        if len(group)<2: continue
        a,b=group[-2:]
        if pd.Period(b['month'],freq='M').ordinal-pd.Period(a['month'],freq='M').ordinal!=1: continue
        common=sorted(set(a['flags'])&set(b['flags']))
        if a['supported'] and b['supported'] and common:
            events.append({'segment':segment,'months':[a['month'],b['month']],'flags':common})
    return events


def review_decision(bundle,week,maturity,rows,drift_flags):
    age=(pd.Timestamp(week)-pd.Timestamp(bundle['as_of'])).days
    months=max(0,pd.Timestamp(maturity).to_period('M').ordinal-pd.Timestamp(bundle['train_cutoff']).to_period('M').ordinal)
    persistent=persistent_flags(rows)
    reasons=[]
    if age>=REVIEW_AGE_DAYS: reasons.append('quarterly_review_due')
    if persistent: reasons.append('persistent_deed_quality_alert')
    if drift_flags: reasons.append('offer_population_change')
    if reasons and months>=NEW_MONTHS:
        status='challenger_review_due'
    elif reasons:
        status='investigate_waiting_for_mature_data'
    else:
        status='monitoring'
    return {'status':status,'release_age_days':age,'new_mature_months':months,
            'reasons':reasons,'persistent_flags':persistent,'automatic_promotion':False}


def post_release_population(bundle, raw, maturity):
    first=pd.Timestamp(bundle['as_of']).to_period('M').end_time.normalize()+pd.Timedelta(days=1)
    last=pd.Timestamp(maturity).normalize()
    if not last.is_month_end:
        last=last-pd.offsets.MonthEnd(1)
    data=deed_population(raw)
    return data[data.valuation_date.between(first,last) & data.district.isin(bundle['districts'])]


def evaluate_deeds(bundle,raw,maturity):
    """Frozen-model replay on previously unseen deed dates after release.
    This is delayed retrospective evaluation, not linked offer-sale outcomes.
    """
    data=post_release_population(bundle,raw,maturity)
    if data.empty:
        return [],pd.DataFrame()
    from .valuation_research import intervals
    parts=[]
    for mode in ('geo','district'):
        cohort=data if mode=='geo' else data[data.market.eq('primary')]
        if cohort.empty: continue
        cohort=cohort.copy()
        cohort['prediction']=bundle['models'][mode].predict(cohort)
        cohort=intervals(cohort,bundle['calibration'][mode])
        cohort['mode']=mode
        cohort['month']=cohort.valuation_date.dt.to_period('M').astype(str)
        parts.append(cohort[['transaction_key','month','mode','market','district','valuation_date',
                             'target_price_per_m2','prediction','lower_80','upper_80','lower_90','upper_90']])
    if not parts: return [],pd.DataFrame()
    predicted=pd.concat(parts,ignore_index=True)
    return cohort_metrics(predicted),predicted


def monitor(bundle,raw,result,week,maturity,model_hash,source_revision,reference_path,output,detail_output=None):
    reference=None
    if reference_path.exists():
        candidate=json.loads(reference_path.read_text(encoding='utf-8'))
        if candidate['model_sha256']==model_hash:
            reference=candidate['snapshot']
    current=score_health(result,reference)
    rows,predictions=evaluate_deeds(bundle,raw,maturity)
    review=review_decision(bundle,week,maturity,rows,current['flags'])
    summary={'as_of':str(pd.Timestamp(week).date()),'model_sha256':model_hash,
             'source_revision':source_revision,'model_release':bundle['as_of'],
             'training_cutoff':bundle['train_cutoff'],'mature_through':str(pd.Timestamp(maturity).date()),
             'reference_status':'available' if reference else 'missing_or_different_release',
             'deed_status':'available' if any(r['supported'] and r['district'] is None for r in rows) else 'awaiting_supported_post_release_deeds',
             'deed_monthly_metrics':rows,'offer_health':current,'review':review}
    output.mkdir(parents=True,exist_ok=True)
    (output/'valuation_quality.json').write_text(json.dumps(summary,indent=2,allow_nan=False),encoding='utf-8')
    # Aggregate monitoring persists every reporting vintage; detailed records stay in research artifacts.
    if detail_output is not None and not predictions.empty:
        detail_output.mkdir(parents=True,exist_ok=True)
        predictions.to_parquet(detail_output/'valuation_deed_predictions.parquet',index=False)
    return summary
