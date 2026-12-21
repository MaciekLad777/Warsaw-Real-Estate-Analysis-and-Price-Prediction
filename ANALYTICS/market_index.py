"""Weekly matched-offer and monthly transaction price indices with validation."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from scipy.sparse.linalg import lsqr
from sklearn.preprocessing import OneHotEncoder

BASE = pd.Timestamp('2025-09-14')
PRICE_MIN, PRICE_MAX = 5000, 100000
DISTANCES = [f'{x}_distance_km' for x in ['centre','train','metro','tram','bus','mall']]


def pct(log_change):
    return 100*np.expm1(log_change)


def eligible(d, price):
    return d.area_m2.between(15,250) & d[price].between(PRICE_MIN,PRICE_MAX)


def prepare(d, price):
    x=d.copy(); x['log_price']=np.log(x[price]); x['log_area']=np.log(x.area_m2)
    x['district']=x.district.fillna('Unknown'); x['size_band']=pd.cut(x.area_m2,[0,40,60,80,120,np.inf],labels=False)
    return x


def stratified(a,b):
    levels=['district','size_band']
    x=a.groupby(levels).log_price.agg(['mean','size']); y=b.groupby(levels).log_price.agg(['mean','size'])
    joined=x.join(y,lsuffix='_0',rsuffix='_1',how='inner'); joined=joined[(joined.size_0>=10)&(joined.size_1>=10)]
    coverage_0=joined.size_0.sum()/len(a); coverage_1=joined.size_1.sum()/len(b)
    weights=(joined.size_0/len(a)+joined.size_1/len(b))/2
    value=np.average(joined.mean_1-joined.mean_0,weights=weights) if weights.sum()>0 else np.nan
    return value,coverage_0,coverage_1,len(joined)


def hedonic(a,b,offers):
    if offers:
        common=set(a.developer_key)&set(b.developer_key)
        a=a[a.developer_key.isin(common)]; b=b[b.developer_key.isin(common)]
    if min(len(a),len(b))<20: return np.nan,None
    x=pd.concat([a,b],ignore_index=True); t=np.r_[np.zeros(len(a)),np.ones(len(b))]
    categories=['district','developer_key'] if offers else ['district']
    cat=OneHotEncoder(handle_unknown='ignore',sparse_output=True).fit_transform(x[categories].astype(str))
    area=x.log_area.to_numpy()-np.log(50); numeric=[t,area,area**2]
    if not offers:
        for col in DISTANCES:
            vals=np.log1p(x[col].to_numpy(dtype=float)); missing=~np.isfinite(vals)
            if missing.any(): numeric.append(missing.astype(float))
            numeric.append(np.where(missing,0,vals-np.nanmedian(vals)))
    model=hstack([csr_matrix(np.column_stack(numeric)),cat],format='csr')
    fit=lsqr(model,x.log_price.to_numpy(),atol=1e-10,btol=1e-10,iter_lim=1000)
    if fit[1] not in [1,2]: raise RuntimeError(f'Hedonic least squares did not converge: {fit[1]}')
    adjusted=x.log_price.to_numpy()-model@fit[0]+t*fit[0][0]
    return float(fit[0][0]),(x,t,adjusted)


def cluster_ci(values,groups,seed=42,replicates=400):
    ids,unique=pd.factorize(groups,sort=True); counts=np.bincount(ids); sums=np.bincount(ids,weights=values)
    if len(unique)<2: return np.nan,np.nan
    rng=np.random.default_rng(seed); ix=rng.integers(0,len(unique),(replicates,len(unique)))
    draws=sums[ix].sum(axis=1)/counts[ix].sum(axis=1)
    return tuple(pct(np.quantile(draws,[.025,.975])))


def pairs(a,b,filter_ratio=True):
    fields=['unit_key','developer_key','area_m2','price_per_m2','log_price','district','source_age_days','explicit_apartment','area_derived','identity_quality','snapshot_date']
    m=a[fields].merge(b[fields],on='unit_key',suffixes=('_0','_1'),validate='one_to_one')
    m['delta']=m.log_price_1-m.log_price_0
    stable=m.developer_key_0.eq(m.developer_key_1)&((m.area_m2_1/m.area_m2_0-1).abs()<=.02)
    valid=m[stable].copy(); extreme=~valid.delta.between(np.log(.5),np.log(2))
    return (valid[~extreme].copy() if filter_ratio else valid),len(m),int(extreme.sum())


def matched_metrics(m,a,b,city=True):
    n=len(m); share0=n/len(a) if len(a) else 0; share1=n/len(b) if len(b) else 0
    developers=m.developer_key_1.nunique(); concentration=m.developer_key_1.value_counts(normalize=True).max() if n else np.nan
    enough=n>=(500 if city else 50) and developers>=(20 if city else 5) and min(share0,share1)>=.35 and concentration<=(.25 if city else .5)
    status='caution_low_overlap' if enough and min(share0,share1)<.5 else ('ok' if enough else 'insufficient_support')
    if n:
        low,high=cluster_ci(m.delta.to_numpy(),m.developer_key_1)
        change=pct(m.delta.mean()); down=m.delta.lt(np.log(.999)); up=m.delta.gt(np.log(1.001))
        equal_dev=pct(m.groupby('developer_key_1').delta.mean().mean())
        largest=m.developer_key_1.value_counts().index[0]; leave=pct(m.loc[m.developer_key_1.ne(largest),'delta'].mean())
    else:
        low=high=change=equal_dev=leave=np.nan; down=up=pd.Series(dtype=bool)
    return {'matched_n':n,'matched_previous_share':share0,'matched_current_share':share1,'matched_developers':developers,
            'largest_developer_share':concentration,'status':status,'matched_change_pct':change,'ci_low_pct':low,'ci_high_pct':high,
            'decrease_share':down.mean(),'increase_share':up.mean(),'unchanged_share':1-down.mean()-up.mean(),
            'equal_developer_change_pct':equal_dev,'exclude_largest_change_pct':leave}


def offer_link(a,b,city=True):
    m,overlap,extreme=pairs(a,b); s,c0,c1,cells=stratified(a,b); h,_=hedonic(a,b,True)
    row={'previous_n':len(a),'current_n':len(b),'previous_developers':a.developer_key.nunique(),'current_developers':b.developer_key.nunique(),
         'previous_median':a.price_per_m2.median(),'current_median':b.price_per_m2.median(),
         'raw_change_pct':100*(b.price_per_m2.median()/a.price_per_m2.median()-1),'stratified_change_pct':pct(s),
         'stratified_previous_share':c0,'stratified_current_share':c1,'stratified_cells':cells,'hedonic_change_pct':pct(h),
         'identity_overlap':overlap,'extreme_ratios':extreme,'new_ids':len(b)-overlap,'disappearing_ids':len(a)-overlap,
         **matched_metrics(m,a,b,city)}
    return row,m


def chain(frame,columns,status=None):
    result=frame.copy()
    for c in columns:
        levels=[]; segments=[]; level=100.; segment=1; interrupted=False
        for i,row in result.iterrows():
            value=row[c]
            if i==result.index[0]: levels.append(100.); segments.append(segment); continue
            if not np.isfinite(value) or (status and row[status]=='insufficient_support'):
                levels.append(np.nan); segments.append(np.nan); interrupted=True; continue
            if interrupted:
                level=100.; segment+=1; interrupted=False
                levels.append(level); segments.append(segment); continue
            level*=1+value/100; levels.append(level); segments.append(segment)
        name=c.replace('_change_pct','_index'); result[name]=levels
        if c=='matched_change_pct': result['segment']=segments
    return result


def stress(a):
    """Fixed synthetic price path with a deterministic expensive-tilted sample."""
    high=a.price_per_m2.ge(a.price_per_m2.median())
    rng=np.random.default_rng(42); keep=high | (rng.random(len(a))<.25)
    b=a[keep].copy(); rows=[]
    for uplift in [0,.01]:
        current=b.copy(); current['price_per_m2']*=1+uplift; current['log_price']+=np.log1p(uplift)
        result,_=offer_link(a,current)
        for method in ['raw','stratified','hedonic','matched']:
            estimate=result[method+'_change_pct']; rows.append({'test':'offer_mix_shock','true_change_pct':100*uplift,'method':method,'estimate_pct':estimate,'absolute_error_pp':abs(estimate-100*uplift),'before_n':len(a),'after_n':len(current)})
    return rows


def sensitivity(m,a,b):
    rows=[]
    def evaluate(label,mask):
        subset=m[mask]; rows.append({'scenario':label,'pairs':len(subset),'developers':subset.developer_key_1.nunique(),'change_pct':pct(subset.delta.mean())})
    evaluate('base',np.ones(len(m),dtype=bool))
    evaluate('fresh_7_days',m.source_age_days_0.le(7)&m.source_age_days_1.le(7))
    evaluate('fresh_2_days',m.source_age_days_0.le(2)&m.source_age_days_1.le(2))
    evaluate('explicit_apartment_both',m.explicit_apartment_0&m.explicit_apartment_1)
    evaluate('known_district_both',m.district_0.ne('Unknown')&m.district_1.ne('Unknown'))
    evaluate('observed_area_both',~m.area_derived_0&~m.area_derived_1)
    evaluate('stable_address_identity',m.identity_quality_0.eq('developer_address_unit')&m.identity_quality_1.eq('developer_address_unit'))
    evaluate('exact_area_0_2pct',(m.area_m2_1/m.area_m2_0-1).abs().le(.002))
    evaluate('new_snapshot',m.snapshot_date_1.ne(m.snapshot_date_0))
    halves=m.developer_key_1.map(lambda x:int(hashlib.sha256(str(x).encode()).hexdigest()[:8],16)%2)
    evaluate('developer_half_0',halves.eq(0)); evaluate('developer_half_1',halves.eq(1))
    unfiltered,_,_=pairs(a,b,False); rows.append({'scenario':'unfiltered_price_ratio','pairs':len(unfiltered),'developers':unfiltered.developer_key_1.nunique(),'change_pct':pct(unfiltered.delta.mean())})
    return rows


def weekly_index(d,out,asof=None):
    d.week_end=pd.to_datetime(d.week_end); d.snapshot_date=pd.to_datetime(d.snapshot_date)
    assert not d.duplicated(['week_end','unit_key']).any()
    coverage=d.groupby('week_end').agg(observed_n=('unit_key','size'),developers=('developer_key','nunique'),explicit_apartment_share=('explicit_apartment','mean'),known_district_share=('district',lambda x:x.notna().mean()),derived_area_share=('area_derived','mean'),fresh_7_share=('source_age_days',lambda x:x.le(7).mean()),conflict_share=('latest_price_conflict','mean')).reset_index()
    last=pd.Timestamp(asof) if asof else coverage.week_end.max()
    calendar=pd.date_range(coverage.week_end.min(),last,freq='W-SUN')
    coverage=coverage.set_index('week_end').reindex(calendar).rename_axis('week_end').reset_index()
    coverage[['observed_n','developers']]=coverage[['observed_n','developers']].fillna(0).astype(int)
    d=prepare(d[eligible(d,'price_per_m2') & d.source_age_days.le(14) & ~d.latest_price_conflict & d.unit_key.notna() & d.developer_key.notna()],'price_per_m2')
    counts=d.groupby('week_end').size(); coverage['eligible_n']=coverage.week_end.map(counts).fillna(0)
    coverage.to_csv(out/'offer_coverage.csv',index=False)
    by={w:g for w,g in d.groupby('week_end') if w>=BASE}; dates=list(pd.date_range(BASE,last,freq='W-SUN')); assert dates[0]==BASE and BASE in by
    empty=d.iloc[0:0]
    assert len(by[BASE])>=1000 and by[BASE].developer_key.nunique()>=20
    changes=[{'week_end':BASE,'current_n':len(by[BASE]),'current_median':by[BASE].price_per_m2.median(),'status':'base'}]; senses=[]; district=[]; stress_rows=[]
    for prev,w in zip(dates,dates[1:]):
        a,b=by.get(prev,empty),by.get(w,empty)
        if a.empty or b.empty:
            changes.append({'week_end':w,'previous_n':len(a),'current_n':len(b),'previous_median':a.price_per_m2.median(),'current_median':b.price_per_m2.median(),'matched_n':0,'matched_developers':0,'status':'insufficient_support'})
            continue
        row,m=offer_link(a,b); changes.append({'week_end':w,**row})
        senses.extend([{'week_end':w,**r} for r in sensitivity(m,a,b)])
        for name in sorted(set(a.district)&set(b.district)-{'Unknown'}):
            aa=a[a.district.eq(name)]; bb=b[b.district.eq(name)]; mm=m[m.district_0.eq(name)&m.district_1.eq(name)]
            district.append({'week_end':w,'district':name,'previous_n':len(aa),'current_n':len(bb),'median':bb.price_per_m2.median(),**matched_metrics(mm,aa,bb,False)})
        print(w.date(),len(a),len(b),row['matched_n'],round(row['matched_change_pct'],4),row['status'],flush=True)
    observed=sorted(by)
    for w in dict.fromkeys([observed[0],observed[len(observed)//2],observed[-1]]):
        stress_rows.extend([{'period':w,**x} for x in stress(by[w])])
    changes=pd.DataFrame(changes); curves=chain(changes,['raw_change_pct','stratified_change_pct','hedonic_change_pct','matched_change_pct'])
    # The research curves retain links, while the publishable series enforces the gate and records segments.
    gated=chain(changes,['matched_change_pct'],status='status'); curves['published_index']=gated.matched_index; curves['segment']=gated.segment
    for n in [4,13,52]:
        valid=gated.segment.eq(gated.segment.shift(n)); curves[f'published_{n}w_change_pct']=(100*(curves.published_index/curves.published_index.shift(n)-1)).where(valid)
    curves['published_1w_change_pct']=curves.matched_change_pct.where(curves.status.isin(['ok','caution_low_overlap']))
    assert curves.iloc[0].published_index==100
    # Prefix recomputation verifies that historical links require no later observations.
    if len(dates)>=3 and dates[-3] in by and dates[-2] in by:
        check,_=offer_link(by[dates[-3]],by[dates[-2]])
        np.testing.assert_allclose(check['matched_change_pct'],curves.iloc[-2].matched_change_pct,atol=1e-12)
        np.testing.assert_allclose(check['hedonic_change_pct'],curves.iloc[-2].hedonic_change_pct,atol=1e-12)
    curves.to_csv(out/'weekly_offer_index.csv',index=False); pd.DataFrame(senses).to_csv(out/'weekly_sensitivity.csv',index=False)
    district=pd.DataFrame(district); district['published_change_pct']=district.matched_change_pct.where(district.status.isin(['ok','caution_low_overlap']))
    district.to_csv(out/'district_weekly_links.csv',index=False)
    district_indices=[]
    for name in sorted(district.district.unique()):
        frame=district[district.district.eq(name)].set_index('week_end').reindex(dates).reset_index(names='week_end')
        frame['district']=name; frame['status']=frame.status.fillna('insufficient_support')
        frame=chain(frame,['matched_change_pct'],status='status')
        frame.loc[frame.status.eq('insufficient_support'),'matched_index']=np.nan
        valid=frame.segment.eq(frame.segment.shift(4))
        frame['change_4w_pct']=(100*(frame.matched_index/frame.matched_index.shift(4)-1)).where(valid)
        district_indices.append(frame)
    pd.concat(district_indices,ignore_index=True).to_csv(out/'district_weekly_index.csv',index=False)
    pd.DataFrame(stress_rows).to_csv(out/'offer_stress_tests.csv',index=False)
    return curves,stress_rows


def transaction_index(raw,out,asof):
    d=raw[raw.strict_eligible & eligible(raw,'target_price_per_m2') & raw.district.notna() & raw.usable_coordinates].copy()
    d['deed_date']=pd.to_datetime(d.deed_date,errors='coerce'); boundary=pd.Timestamp(asof)-pd.Timedelta(days=180)
    mature=boundary if boundary.is_month_end else boundary-pd.offsets.MonthEnd(1)
    d=d[d.deed_date.between('2023-01-01',mature)]; d['month']=d.deed_date.dt.to_period('M').astype(str)
    d=prepare(d,'target_price_per_m2'); d['building_key']=d.district.astype(str)+'/'+d.street.fillna('').astype(str)+'/'+d.building.fillna('').astype(str)
    missing=d.street.isna()|d.building.isna(); d.loc[missing,'building_key']=d.loc[missing,'district'].astype(str)+'/'+d.loc[missing,'longitude'].round(4).astype(str)+'/'+d.loc[missing,'latitude'].round(4).astype(str)
    rows=[]; stress_rows=[]; all_series=[]
    for market,g in d.groupby('market'):
        by={date:frame for date,frame in g.groupby('month')}; months=sorted(by)
        series=[{'month':months[0],'market':market,'current_n':len(by[months[0]]),'current_median':by[months[0]].target_price_per_m2.median(),'status':'base'}]
        for prev,w in zip(months,months[1:]):
            a,b=by[prev],by[w]; assert pd.Period(w).ordinal-pd.Period(prev).ordinal==1
            strat,c0,c1,cells=stratified(a,b); estimate,detail=hedonic(a,b,False)
            x,t,adjusted=detail; # fixed-fit clustered diagnostic, resampling both periods together
            ids,_=pd.factorize(x.building_key,sort=True); n=len(np.unique(ids)); rng=np.random.default_rng(42)
            s0=np.bincount(ids,weights=adjusted*(t==0),minlength=n); s1=np.bincount(ids,weights=adjusted*(t==1),minlength=n)
            n0=np.bincount(ids,weights=(t==0),minlength=n); n1=np.bincount(ids,weights=(t==1),minlength=n)
            ix=rng.integers(0,n,(400,n)); delta=s1[ix].sum(axis=1)/n1[ix].sum(axis=1)-s0[ix].sum(axis=1)/n0[ix].sum(axis=1); low,high=pct(np.quantile(delta,[.025,.975]))
            series.append({'month':w,'market':market,'previous_n':len(a),'current_n':len(b),'current_median':b.target_price_per_m2.median(),
                           'raw_change_pct':100*(b.target_price_per_m2.median()/a.target_price_per_m2.median()-1),'stratified_change_pct':pct(strat),
                           'hedonic_change_pct':pct(estimate),'stratified_previous_share':c0,'stratified_current_share':c1,'stratified_cells':cells,
                           'ci_low_pct':low,'ci_high_pct':high,'status':'ok' if min(len(a),len(b))>=300 else 'insufficient_support'})
        for month in [months[0],months[len(months)//2],months[-1]]:
            a=by[month]; rng=np.random.default_rng(42)
            # Select by observable district composition, independently of residual price within district.
            district_levels=a.groupby('district').log_price.mean(); expensive=district_levels[district_levels.ge(district_levels.median())].index
            b=a[a.district.isin(expensive)|(rng.random(len(a))<.25)].copy()
            for uplift in [0,.01]:
                current=b.copy(); current.log_price+=np.log1p(uplift); current.target_price_per_m2*=1+uplift
                strat,*_=stratified(a,current); hedge,_=hedonic(a,current,False)
                for method,change in [('raw',100*(current.target_price_per_m2.median()/a.target_price_per_m2.median()-1)),('stratified',pct(strat)),('hedonic',pct(hedge))]:
                    stress_rows.append({'market':market,'month':month,'true_change_pct':100*uplift,'method':method,'estimate_pct':change,'absolute_error_pp':abs(change-uplift*100)})
        frame=pd.DataFrame(series); curves=chain(frame,['raw_change_pct','stratified_change_pct','hedonic_change_pct'])
        curves['published_index']=chain(frame,['hedonic_change_pct'],status='status').hedonic_index
        curves['published_change_pct']=curves.hedonic_change_pct.where(curves.status.eq('ok'))
        all_series.append(curves)
    full=pd.concat(all_series,ignore_index=True); full.to_csv(out/'monthly_transaction_index.csv',index=False)
    full['quarter']=pd.PeriodIndex(full.month,freq='M').asfreq('Q').astype(str)
    quarter=full.groupby(['market','quarter']).agg(months=('month','size'),transactions=('current_n','sum'),index=('published_index','mean')).reset_index(); quarter=quarter[quarter.months.eq(3)]
    quarter.to_csv(out/'quarterly_transaction_index.csv',index=False); pd.DataFrame(stress_rows).to_csv(out/'transaction_stress_tests.csv',index=False)
    return full,stress_rows,str(mature.date())


def main(data,out,asof):
    out.mkdir(parents=True,exist_ok=True)
    offers=pd.read_parquet(data/'weekly_offers.parquet')
    offers=offers[pd.to_datetime(offers.week_end).le(pd.Timestamp(asof))]
    weekly,stress1=weekly_index(offers,out,asof)
    del offers
    monthly,stress2,mature=transaction_index(pd.read_parquet(data/'transactions.parquet'),out,asof)
    summary={'as_of':asof,'source_revision':json.loads((data/'manifest.json').read_text())['data_revision'],'code_revision':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
             'offer_base':str(BASE.date()),'weekly_links':len(weekly)-1,'weekly_status_counts':weekly.status.value_counts().to_dict(),
             'transaction_mature_through':mature,'transaction_months':monthly.groupby('market').size().to_dict(),
             'offer_stress_mean_abs_error_pp':pd.DataFrame(stress1).groupby('method').absolute_error_pp.mean().to_dict(),
             'transaction_stress_mean_abs_error_pp':pd.DataFrame(stress2).groupby('method').absolute_error_pp.mean().to_dict(),
             'input_sha256':{name:hashlib.file_digest((data/name).open('rb'),'sha256').hexdigest() for name in ['weekly_offers.parquet','transactions.parquet']}}
    (out/'summary.json').write_text(json.dumps(summary,indent=2,default=str)); print(json.dumps(summary,indent=2),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--data',type=Path,required=True); parser.add_argument('--out',type=Path,required=True); parser.add_argument('--as-of',required=True); args=parser.parse_args(); main(args.data,args.out,args.as_of)


