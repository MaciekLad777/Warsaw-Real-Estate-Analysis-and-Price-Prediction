"""Reproducible experiments for local asking-price comparison methods."""
import argparse,json,hashlib,subprocess
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from .local_peers import compare,valid_reference,SPECS
from .opportunity_screen import peer_reference

DEV=['2026-11-22','2026-11-29','2026-12-06']; TEST=['2026-12-13','2026-12-20']


def references(x):
    out=compare(x); out['legacy']=pd.DataFrame({'reference':peer_reference(x)},index=x.index); return out


def price_metrics(x,refs):
    y=x.observed_asking_price_per_m2; common=pd.DataFrame({k:v.reference for k,v in refs.items()}).notna().all(axis=1); valid=valid_reference(x); rows=[]
    for name,r in refs.items():
        support=valid&r.reference.notna(); same=valid&common; error=np.abs(r.reference-y)/y; gap=1-y/r.reference
        rows.append(dict(method=name,n_valid=int(valid.sum()),supported=int(support.sum()),coverage=float(support.sum()/valid.sum()),common_n=int(same.sum()),mdape=float(error[support].median()),common_mdape=float(error[same].median()),mean_ape=float(error[support].mean()),bias=float((r.reference[support]-y[support]).mean()),common_bias=float((r.reference[same]-y[same]).mean()),alerts=int((gap.ge(.1)&support).sum()),median_peers=float(r.n_profiles[support].median()) if 'n_profiles' in r else np.nan,median_groups=float(r.n_groups[support].median()) if 'n_groups' in r else np.nan))
    return rows


def ap(y,s):
    order=pd.DataFrame({'y':y,'score':s}).sort_values('score',ascending=False); groups=order.groupby('score',sort=False).y.agg(['sum','size']); return float(((groups['sum'].cumsum()/groups['size'].cumsum())*groups['sum']).sum()/groups['sum'].sum()) if groups['sum'].sum() else np.nan


def synthetic(t,out):
    t=t[t.strict_eligible&t.usable_coordinates&t.market.eq('primary')&t.district.notna()&t.area_m2.between(15,250)&t.target_price_per_m2.between(5000,100000)].copy(); t['date']=pd.to_datetime(t.deed_date,errors='coerce'); t['unit_key']=t.transaction_key
    street=t.street.fillna('').str.strip().str.lower(); building=t.building.fillna('').str.strip().str.lower(); t['developer_key']=(t.district+'|'+street+'|'+building).where(street.ne('')&building.ne(''),t.longitude.round(4).astype(str)+'|'+t.latitude.round(4).astype(str)); results=[]
    for start,end in [('2025-01-01','2025-03-31'),('2025-04-01','2025-06-30'),('2026-01-01','2026-03-31'),('2026-04-01','2026-05-31')]:
        base=t[t.date.between(start,end)].copy().reset_index(drop=True)
        for seed in range(3):
            x=base.copy(); rng=np.random.default_rng(seed); adjustment=rng.choice([-.20,-.10,0,.10,.25],len(x),p=[.12,.18,.3,.25,.15]); x['observed_asking_price_per_m2']=x.target_price_per_m2*(1+adjustment); truth=adjustment<=-.10; refs=references(x); common=pd.DataFrame({k:v.reference for k,v in refs.items()}).notna().all(axis=1)
            for name,r in refs.items():
                for cohort,mask in [('supported',r.reference.notna()),('common',common)]:
                    y=truth[mask.to_numpy()]; gap=(1-x.observed_asking_price_per_m2/r.reference)[mask].to_numpy(); order=np.argsort(-gap,kind='stable'); result={'origin':start,'replicate':seed,'method':name,'cohort':cohort,'n':len(y),'coverage':len(y)/len(x),'positive_rate':y.mean() if len(y) else np.nan,'ap':ap(y,gap)}
                    for frac in [.01,.1]: result[f'precision_{int(frac*100)}']=y[order[:max(1,int(np.ceil(len(y)*frac)))]].mean() if len(y) else np.nan
                    results.append(result)
            print('synthetic',start,seed,flush=True)
    pd.DataFrame(results).to_csv(out/'synthetic.csv',index=False)


def main(data,valuations,out):
    out.mkdir(parents=True,exist_ok=True); offers=pd.read_parquet(data/'weekly_offers.parquet'); offers.week_end=pd.to_datetime(offers.week_end); offers['observed_asking_price_per_m2']=offers.price_per_m2; offers['price_consistency_conflict']=offers.price_pln.gt(0)&((offers.price_pln/(offers.price_per_m2*offers.area_m2)-1).abs()>.05)
    rows=[]; by_district=[]; latest=None
    for week in DEV+TEST:
        x=offers[offers.week_end.eq(week)].copy().reset_index(drop=True); refs=references(x); rows.extend([{'week':week,'split':'development' if week in DEV else 'retrospective_test',**r} for r in price_metrics(x,refs)]); print('weekly',week,flush=True)
        if week==TEST[-1]: latest=(x,refs)
    table=pd.DataFrame(rows);table.to_csv(out/'actual_reference_validation.csv',index=False)
    dev=table[table.split.eq('development')].groupby('method')[['coverage','common_mdape']].mean(); qualified=dev[(dev.index!='legacy')&dev.coverage.ge(.6)];
    if qualified.empty: selected='balanced_3km'; reason='No method met minimum development coverage; retain broadest balanced support with explicit missing references'
    else:
        best=qualified.common_mdape.min(); tied=qualified[qualified.common_mdape.le(best*1.05)]; balanced=tied[tied.index.str.startswith('balanced')]; selected=(balanced if len(balanced) else tied).sort_values(['common_mdape','coverage'],ascending=[True,False]).index[0]; reason='Common-support development MdAPE with 60% minimum coverage and 5% balanced-method preference'
    x,refs=latest; v=pd.read_parquet(valuations); x=x[['unit_key','longitude','latitude','area_m2','developer_key','district','street','observed_asking_price_per_m2']].merge(v[['unit_key','eligible_priority','prediction','point_gap','tier']],on='unit_key',validate='one_to_one');
    # Merge via original unit-key order rather than relying on an external file's row ordering.
    raw=latest[0]; evidence=raw[['unit_key']].copy()
    for name,r in refs.items():
        evidence[name+'_reference']=r.reference.to_numpy(); evidence[name+'_gap']=1-raw.price_per_m2.to_numpy()/r.reference.to_numpy()
        if 'n_groups' in r: evidence[name+'_n_groups']=r.n_groups.to_numpy(); evidence[name+'_n_profiles']=r.n_profiles.to_numpy()
    x=x.merge(evidence,on='unit_key',validate='one_to_one'); stats=[]
    for method in refs:
        support=x.eligible_priority & x[method+'_reference'].notna(); alerts=support & x[method+'_gap'].ge(.1); concordant=alerts & x.point_gap.ge(0)
        stats.append({'method':method,'eligible':int(x.eligible_priority.sum()),'supported':int(support.sum()),'alerts':int(alerts.sum()),'divergent':int((alerts&x.point_gap.lt(0)).sum()),'concordant':int(concordant.sum()),'median_model_gap_alerts':x.loc[alerts,'point_gap'].median(),'median_peer_gap_alerts':x.loc[alerts,method+'_gap'].median()})
        for district,g in x[support].groupby('district'):
            a=g[g[method+'_gap'].ge(.1)]; by_district.append({'method':method,'district':district,'supported_n':len(g),'alerts':len(a),'divergent':int(a.point_gap.lt(0).sum()),'median_reference':g[method+'_reference'].median()})
    pd.DataFrame(stats).to_csv(out/'latest_signal_comparison.csv',index=False); pd.DataFrame(by_district).to_csv(out/'district_comparison.csv',index=False); x.to_parquet(out/'latest_peer_comparisons.parquet',index=False)
    x[x.eligible_priority].sort_values(selected+'_gap',ascending=False).head(30).to_csv(out/'examples.csv',index=False)
    synthetic(pd.read_parquet(data/'transactions.parquet'),out)
    summary={'selected':selected,'selection_reason':reason,'development':dev.reset_index().to_dict('records'),'source_asof':'2026-12-20','comparison_population':'historical retrospective and synthetic; no untouched offer-sale outcomes'}; (out/'summary.json').write_text(json.dumps(summary,indent=2)); print(json.dumps(summary,indent=2),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--valuations',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();main(a.data,a.valuations,a.out)
