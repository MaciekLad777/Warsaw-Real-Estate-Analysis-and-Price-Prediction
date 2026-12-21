"""Build and validate a publication vintage for Warsaw Weekly Intelligence.

Data, model revisions, and quality decisions remain reproducible. Research-only
probabilities are stored outside the published static site.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import shutil
from datetime import datetime, timezone
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from .market_index import weekly_index, transaction_index, eligible
from .opportunity_research import screen_week
from .opportunity_screen import shortlist, ranked
from .repricing_model import prepare_panel, label_panel, calibrated
from .market_outlook import forecast, forecast_frame
from .prediction_monitor import mature_repricing,mature_outlook,prospective_summary
from .predictive_audit import ADAPTIVE,adaptive_name,adaptive_prediction
from .valuation_research import cutoff
from .valuation_monitor import monitor as monitor_valuation

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=ROOT/'docs/evidence'
VALUATION=ROOT/'MODEL/weekly_valuation/valuation_model.joblib'
REPRICING=ROOT/'MODEL/weekly_repricing/repricing_model.joblib'
BRAND='#155e63'; MUTED='#8e9da8'; INK='#142b36'; GOLD='#b58a4d'


def digest(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def records(frame): return json.loads(frame.to_json(orient='records',date_format='iso',date_unit='s'))


def write_json(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')


def safe(value):
    if isinstance(value,dict): return {str(k):safe(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)): return [safe(v) for v in value]
    if isinstance(value,(pd.Timestamp,datetime)): return value.isoformat()
    if isinstance(value,(np.integer,np.bool_)): return value.item()
    if isinstance(value,(np.floating,float)): return float(value) if np.isfinite(value) else None
    if value is pd.NA: return None
    return value


def transaction_maturity(raw,week):
    # Stop at the first calendar month whose two markets lack the predeclared
    # minimum support. The late registry can be sparse despite elapsed time.
    maturity=cutoff(week); r=raw[raw.strict_eligible & raw.district.notna() & raw.usable_coordinates & eligible(raw,'target_price_per_m2')].copy()
    r['month']=pd.to_datetime(r.deed_date,errors='coerce').dt.to_period('M'); counts=r.groupby(['month','market']).size().unstack(fill_value=0)
    last=None
    for month in pd.period_range('2023-01',maturity.to_period('M'),freq='M'):
        if month not in counts.index or min(counts.loc[month].get('primary',0),counts.loc[month].get('secondary',0))<300: break
        last=month.end_time.normalize()
    if last is None: raise ValueError('No contiguous mature transaction period meeting support gate')
    return last,maturity


def charts(weekly,monthly,coverage,path):
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,'axes.labelcolor':INK,'xtick.color':'#63737a','ytick.color':'#63737a','axes.facecolor':'white','figure.facecolor':'white','grid.color':'#e4e9e9','grid.linewidth':.8})
    fig,ax=plt.subplots(figsize=(11,3.8)); ax.plot(weekly.week_end,weekly.raw_index,color=MUTED,lw=1.6,label='Raw asking median'); ax.plot(weekly.week_end,weekly.hedonic_index,color=GOLD,lw=1.5,alpha=.84,label='Hedonic check'); ax.plot(weekly.week_end,weekly.published_index,color=BRAND,lw=2.8,label='Matched-unit index'); ax.axhline(100,color='#c4cecf',lw=.8); ax.grid(axis='y'); ax.set_ylabel('Supported segment base = 100'); ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3));ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'));ax.legend(loc='upper left',frameon=False,ncol=3,fontsize=9); fig.tight_layout(); fig.savefig(path/'asking-index.png',dpi=150,bbox_inches='tight');plt.close(fig)
    fig,ax=plt.subplots(figsize=(10.5,3.5));
    for market,color in [('primary',BRAND),('secondary',GOLD)]:
        g=monthly[monthly.market.eq(market)]; ax.plot(pd.to_datetime(g.month),g.published_index,color=color,lw=2.4,label=market.title())
    ax.axhline(100,color='#c4cecf',lw=.8);ax.grid(axis='y');ax.set_ylabel('Jan 2023 = 100');ax.xaxis.set_major_locator(mdates.MonthLocator(interval=6));ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'));ax.legend(loc='upper left',frameon=False);fig.tight_layout();fig.savefig(path/'deed-index.png',dpi=150,bbox_inches='tight');plt.close(fig)
    fig,ax=plt.subplots(figsize=(10.5,2.4)); ax.fill_between(coverage.week_end,0,coverage.observed_n,color='#dfeaec'); ax.plot(coverage.week_end,coverage.observed_n,color=BRAND,lw=1.8);ax.grid(axis='y');ax.set_ylabel('Observed units');ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3));ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'));fig.tight_layout();fig.savefig(path/'coverage.png',dpi=150,bbox_inches='tight');plt.close(fig)


def research_monitor(panel,weekly,week,report_history,monitor,source_revision):
    model=joblib.load(REPRICING)
    current=panel[panel.week_end.eq(week)].copy()
    assert len(current)>0
    research=current[['unit_key','week_end','developer_key','area_m2','price_per_m2','snapshot_date']].copy()
    research['selected']=calibrated(model['calibration'],model['model'].predict(current))
    research['challenger']=calibrated(model['challenger_calibration'],model['challenger'].predict(current))
    research['developer_prior']=model['developer_prior'].predict(current)
    research['status']='research_only'
    labels=label_panel(panel,week)
    audit_path=EVIDENCE/'predictive_validation/summary.json'
    audit=json.loads(audit_path.read_text()) if audit_path.exists() else {}
    selected=audit.get('repricing',{}).get('adaptive_candidate')
    rank_candidate=audit.get('repricing',{}).get('adaptive_rank_candidate')
    for key,recipe in [('adaptive',selected),('adaptive_rank',rank_candidate)]:
        if recipe:
            method,weeks=next((m,k) for m,k in ADAPTIVE if adaptive_name(m,k)==recipe)
            research[key]=adaptive_prediction(labels,current,week,method,weeks)
    research.to_parquet(monitor/'repricing.parquet',index=False)
    write_json(monitor/'repricing_metadata.json',{'model_sha256':digest(REPRICING),'source_revision':source_revision,
                                                'origin':str(week.date()),'adaptive_recipe':selected,'adaptive_rank_recipe':rank_candidate})
    outlook=[]
    for release in json.loads((EVIDENCE/'outlook/summary.json').read_text()):
        h=int(release['horizon']); w=forecast_frame(weekly,h)
        methods=[release['chosen']]
        methods.extend(r['method'] for r in audit.get('outlook',[]) if r['horizon']==h and r['is_additional_candidate'])
        for recipe in dict.fromkeys(methods):
            value=None
            if pd.notna(w.segment.iloc[-1]) and len(w.loc[w.segment.eq(w.segment.iloc[-1]),'log_return'].dropna())>=20 and pd.notna(w.published_index.iloc[-1]):
                value=forecast(w,len(w)-1,h,recipe)
            outlook.append({'origin':str(week.date()),'horizon':h,'target_date':str((week+pd.Timedelta(weeks=h)).date()),
                            'recipe':recipe,'origin_index':safe(w.published_index.iloc[-1]),'origin_segment':safe(w.segment.iloc[-1]),
                            'source_revision':source_revision,'research_prediction_pct':safe(value),'status':'research_only'})
    write_json(monitor/'outlook.json',safe(outlook))
    reprice_rows,previous_reprice=mature_repricing(report_history,labels,week,source_revision)
    outlook_rows,previous_outlook=mature_outlook(report_history,weekly,week,source_revision)
    write_json(monitor/'matured_repricing.json',safe({'evaluations':reprice_rows}))
    write_json(monitor/'matured_outlook.json',safe({'evaluations':outlook_rows}))
    summary=prospective_summary(previous_reprice+reprice_rows,previous_outlook+outlook_rows)
    write_json(monitor/'prospective_validation.json',safe(summary))
    public={'status':'research_only','adaptive_recipe':selected,'adaptive_rank_recipe':rank_candidate,
            'repricing_evaluated_origins':len({r['origin'] for r in previous_reprice+reprice_rows if r.get('status')=='evaluated'}),
            'outlook_evaluated_origins':len({(r['origin'],r['horizon']) for r in previous_outlook+outlook_rows if r.get('status')=='evaluated'})}
    return len(research),bool(public['repricing_evaluated_origins']),public


def public_candidates(result):
    # Only eligible, potentially actionable comparison records appear in the web search.
    rows=result[result.eligible_priority & (result.tier.isin(['strong_reference_gap','priority_inspection','watchlist'])|result.peer_gap.ge(.10))].copy()
    cols=['unit_key','district','street','unit_id','area_m2','total_price_reference','observed_asking_price_per_m2','prediction','lower_80','upper_80','lower_90','upper_90','point_gap','conservative_gap','peer_gap','peer_reference','peer_signal','peer_n_profiles','peer_n_groups','peer_radius_km','peer_median_distance_km','change_4w_pct','change_1w_pct','tier','review_flags','source_age_days','similar_offer_count','url','developer_key','comparison_profile','project']
    # Remove internal identity strings from public client payload; compact stable
    # group IDs support diversification client side. Source unit IDs remain links.
    rows=rows[cols].copy(); rows['developer_group']=rows.developer_key.map(lambda value: hashlib.sha256(str(value).encode()).hexdigest()[:10]); rows['profile_group']=rows.comparison_profile.map(lambda value:hashlib.sha256(str(value).encode()).hexdigest()[:12]); rows['project_group']=(rows.developer_group+'|'+rows.project.fillna(rows.street).fillna('')).map(lambda value:hashlib.sha256(str(value).encode()).hexdigest()[:12]); rows=rows.drop(columns=['developer_key','comparison_profile','project']); rows['url']=rows.url.where(rows.url.str.startswith('https://',na=False),'')
    return rows


def archive_index(site):
    entries=[]
    for folder in sorted((site/'weeks').iterdir(),reverse=True):
        if not (folder/'report.json').exists():continue
        report=json.loads((folder/'report.json').read_text(encoding='utf8')); entries.append({'week':folder.name,'count':report['coverage']['observed_n'],'index':report['headline']['published_index']})
    if not entries: raise RuntimeError('No complete publication vintage')
    latest=entries[0]['week']; (site/'index.html').write_text(f'<!doctype html><html lang="en"><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=weeks/{latest}/"><title>Warsaw Market Intelligence</title><p><a href="weeks/{latest}/">Open latest weekly report</a></p></html>',encoding='utf8')
    links=''.join(f'<li><a href="weeks/{x["week"]}/">Week ending {x["week"]}</a><span>{x["count"]:,} observed units</span></li>' for x in entries)
    (site/'archive.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Weekly archive | Warsaw Market Intelligence</title><style>body{font-family:system-ui;background:#f4f6f4;color:#142b36;max-width:780px;margin:60px auto;padding:20px}a{color:#155e63}li{display:flex;justify-content:space-between;padding:18px;border-bottom:1px solid #d5dddd}ul{padding:0;list-style:none}span{color:#60757b}</style><a href="index.html">Latest report</a><h1>Weekly report archive</h1><p>Original publication vintages are retained.</p><ul>'+links+'</ul></html>',encoding='utf8')


def build(data,archive,work,source_dir,asof):
    week=pd.Timestamp(asof); assert week.dayofweek==6,'Report cutoff must be Sunday'
    site=archive/'site'; reportdir=site/'weeks'/asof; monitoring=archive/'monitoring'; monitor=monitoring/asof
    if (reportdir/'report.json').exists():
        print('Publication vintage already exists; preserving original',asof); archive_index(site); return
    reportdir.mkdir(parents=True,exist_ok=False); monitor.mkdir(parents=True,exist_ok=True); work.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((data/'manifest.json').read_text(encoding='utf8')); assert manifest['as_of']==asof
    offers=pd.read_parquet(data/'weekly_offers.parquet'); features=pd.read_parquet(data/'valuation_scoring.parquet'); raw=pd.read_parquet(data/'transactions.parquet'); offers=offers[pd.to_datetime(offers.week_end).le(week)]
    weekly,_=weekly_index(offers,work,week); coverage=pd.read_csv(work/'offer_coverage.csv',parse_dates=['week_end']); weekly.week_end=pd.to_datetime(weekly.week_end); current=weekly.iloc[-1]; assert current.week_end==week
    safe_month,policy_month=transaction_maturity(raw,week); monthly,_,actual_maturity=transaction_index(raw,work,str((safe_month+pd.Timedelta(days=180)).date())); assert actual_maturity==str(safe_month.date())
    bundle=joblib.load(VALUATION); assert pd.Timestamp(bundle['as_of'])<=week
    result=screen_week(bundle,offers,features,week); assert len(result)==int(coverage.iloc[-1].observed_n) and result.unit_key.is_unique
    quality=coverage.iloc[-1]; prior=coverage.iloc[-2]; source_warn=[]
    if current.status!='ok': source_warn.append('Index support flag: '+str(current.status))
    if quality.observed_n<.5*prior.observed_n: source_warn.append('Observed stock fell by more than half; coverage may have changed.')
    if quality.fresh_7_share<.8: source_warn.append('Fewer than 80% of observed units have source age within seven days.')
    if safe_month<policy_month: source_warn.append('Latest nominally mature registry month lacks support; transaction index stops at the preceding supported month.')
    model_age=(week-pd.Timestamp(bundle['as_of'])).days
    if model_age>90: source_warn.append('Valuation release is more than 90 days old; verify individual references with current comparable data.')
    if (week-pd.Timestamp(bundle['train_cutoff'])).days>240: source_warn.append('Mature transaction training data are more than eight months behind the reporting week.')
    source_run=json.loads((source_dir/'last_run.json').read_text(encoding='utf8')) if (source_dir/'last_run.json').exists() else {}
    for key,label in [('catalog_status','Offer catalog'),('rcn_status','Transaction registry'),('archive_status','Municipal archive'),('wfs_status','RCN WFS')]:
        if source_run.get(key) not in ['checked','success']: source_warn.append(label+' source status: '+str(source_run.get(key,'unknown')))
    index=pd.read_csv(work/'weekly_offer_index.csv'); panel=prepare_panel(offers,index); score_n,matured,predictive_monitoring=research_monitor(panel,weekly,week,monitoring,monitor,manifest['data_revision'])
    valuation_health=monitor_valuation(bundle,raw,result,week,safe_month,digest(VALUATION),
                                      manifest['data_revision'],EVIDENCE/'valuation_monitoring/offer_reference.json',
                                      monitor,work)
    health=valuation_health['offer_health']; review=valuation_health['review']
    valuation_status={'reference_status':valuation_health['reference_status'],
                      'deed_status':valuation_health['deed_status'],'mature_through':valuation_health['mature_through'],
                      'geo_share':health['geo_share'],'estimated_share':health['estimated_share'],
                      'drift_flags':health['flags'],'review':review,
                      'recent_deed_metrics':[row for row in valuation_health['deed_monthly_metrics']
                                             if row['district'] is None and row['month']==str(safe_month.to_period('M'))]}
    priority=shortlist(result); watch=shortlist(result,watchlist=True); peer=shortlist(result,peer_comparison=True); context=shortlist(result,peer_context=True)
    candidate=public_candidates(result); public_payload=records(candidate.drop(columns=['unit_key']))
    assert len(candidate)==len(public_payload) and not any('research_probability' in obj for obj in public_payload)
    assert priority.conservative_gap.ge(0).all() and watch.tier.eq('watchlist').all() and peer.peer_signal.eq('concordant').all() and context.peer_signal.eq('divergent').all()
    model_counts=result.valuation_mode.value_counts().to_dict(); tier_counts=result.tier.value_counts().to_dict(); district=pd.read_csv(work/'district_weekly_links.csv'); d=district[district.week_end.eq(asof)].copy(); district_price=result.groupby('district').observed_asking_price_per_m2.agg(['median','size']).reset_index(); d=d.merge(district_price,on='district',how='outer',suffixes=('_eligible','_all')); d['status']=d.status.fillna('insufficient_support')
    tx=monthly.groupby('market',sort=False).tail(1); drivers=pd.read_csv(EVIDENCE/'price_drivers/rcn_shap_importance.csv').head(9); validation=pd.read_csv(EVIDENCE/'valuation/holdout_metrics.csv'); val=validation[(validation.dimension=='market')&(validation.group=='primary')]
    old_reports=sorted((site/'weeks').glob('*/report.json')); old_reports=[p for p in old_reports if p.parent.name<asof]; revision=None
    if old_reports:
        prev=json.loads(old_reports[-1].read_text(encoding='utf8')); prev_week=prev['as_of']; rec=weekly[weekly.week_end.eq(prev_week)]
        if len(rec) and prev['headline']['published_index'] is not None and pd.notna(rec.iloc[0].published_index): revision={'week':prev_week,'original_index':prev['headline']['published_index'],'recalculated_index':float(rec.iloc[0].published_index),'difference':float(rec.iloc[0].published_index-prev['headline']['published_index'])}
    matched=current.matched_n; head={k:safe(current[k]) for k in ['published_index','segment','published_1w_change_pct','published_4w_change_pct','published_13w_change_pct','published_52w_change_pct','matched_n','matched_developers','matched_current_share','ci_low_pct','ci_high_pct','status','current_median','raw_change_pct','new_ids','disappearing_ids','decrease_share','increase_share','unchanged_share']}
    if current.status=='insufficient_support': head['published_1w_change_pct']=None;head['ci_low_pct']=None;head['ci_high_pct']=None
    quality_dict={k:safe(quality[k]) for k in ['observed_n','eligible_n','developers','known_district_share','explicit_apartment_share','derived_area_share','fresh_7_share','conflict_share']}
    data_report={'as_of':asof,'published_at_utc':datetime.now(timezone.utc).isoformat(),'source_revision':manifest['data_revision'],'code_revision':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'workflow_run':str(__import__('os').environ.get('GITHUB_RUN_ID','local')),'coverage':quality_dict,'headline':head,'districts':records(d),'transaction':records(tx),'transaction_policy_through':str(policy_month.date()),'transaction_mature_through':actual_maturity,'model_counts':model_counts,'tier_counts':tier_counts,'priority_count':len(priority),'watchlist_count':len(watch),'peer_list_count':len(peer),'peer_candidates':int(result.peer_signal.eq('concordant').sum()),'peer_context_candidates':int(result.peer_signal.eq('divergent').sum()),'peer_supported':int((result.eligible_priority&result.peer_reference.notna()).sum()),'peer_method':'balanced_2km','eligible_priority':int(result.eligible_priority.sum()),'model_as_of':bundle['as_of'],'training_cutoff':bundle['train_cutoff'],'model_age_days':model_age,'valuation_validation':records(val),'valuation_quality':valuation_status,'drivers':records(drivers),'price_cuts':int((result.change_4w_pct.le(-1)&result.eligible_priority).sum()),'price_cuts_comparable':int((result.change_4w_pct.notna()&result.eligible_priority).sum()),'warnings':source_warn,'revision':revision,'repricing_status':'research_only','outlook_status':'research_only','repricing_scored':score_n,'prospective_matured':bool(matured),'predictive_monitoring':predictive_monitoring,'source_status':{k:source_run.get(k) for k in ['first_observed','last_observed','catalog_status','offers_status','rcn_status','archive_status','wfs_status']},'valuation_model_sha256':digest(VALUATION),'repricing_model_sha256':digest(REPRICING),'input_files':manifest['files']}
    write_json(reportdir/'valuation_quality.json',safe(valuation_health));
    write_json(reportdir/'report.json',safe(data_report)); write_json(reportdir/'candidates.json',public_payload)
    # Compact public evidence and private-labelled research artifacts are separated.
    for name in ['weekly_offer_index.csv','monthly_transaction_index.csv','district_weekly_links.csv','offer_coverage.csv']: shutil.copy2(work/name,reportdir/name)
    result.to_parquet(work/'all_opportunities.parquet',index=False)
    for name,frame in [('priority',priority),('watchlist',watch),('peer_comparison',peer),('peer_context',context)]: frame.to_csv(work/(name+'.csv'),index=False)
    charts(weekly,monthly,coverage,reportdir)
    template=(ROOT/'REPORTS/weekly.html').read_text(encoding='utf8'); payload=json.dumps(safe(data_report),ensure_ascii=False,allow_nan=False).replace('<','\\u003c'); page=template.replace('@@REPORT_DATA@@',payload).replace('@@WEEK@@',asof); (reportdir/'index.html').write_text(page,encoding='utf8')
    # A complete vintage is discoverable only after all assets are produced.
    assert len(candidate)==pd.read_json(reportdir/'candidates.json').shape[0] if len(candidate) else True
    assert all((reportdir/name).stat().st_size>100 for name in ['index.html','asking-index.png','deed-index.png','coverage.png','report.json'])
    archive_index(site); print(json.dumps(safe({'week':asof,'source':manifest['data_revision'],'observed':len(result),'priority':len(priority),'watchlist':len(watch),'peer':len(peer),'model_coverage':model_counts,'index_status':current.status,'warnings':source_warn}),indent=2),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--archive',type=Path,required=True);p.add_argument('--work',type=Path,required=True);p.add_argument('--source-dir',type=Path,required=True);p.add_argument('--as-of',required=True);a=p.parse_args();build(a.data,a.archive,a.work,a.source_dir,a.as_of)




