"""Opportunity screen: transparent valuation-relative ranking and source checks."""
import numpy as np
import pandas as pd
from .local_peers import active_reference, ACTIVE_SPEC

METHODS=['cheap_price','peer_gap','point_gap','conservative_gap','standardized_gap','composite']


def history(offers,week):
    p=offers[pd.to_datetime(offers.week_end).le(week)].copy(); p['week_end']=pd.to_datetime(p.week_end); p['snapshot_date']=pd.to_datetime(p.snapshot_date)
    now=p[p.week_end.eq(week)].copy(); assert not now.unit_key.duplicated().any()
    now['history_weeks']=now.unit_key.map(p.groupby('unit_key').week_end.nunique())
    for days in [7,28]:
        earlier=p[p.week_end.eq(week-pd.Timedelta(days=days))][['unit_key','developer_key','area_m2','price_per_m2','snapshot_date']].rename(columns={k:k+'_prior' for k in ['developer_key','area_m2','price_per_m2','snapshot_date']})
        merged=now[['unit_key','developer_key','area_m2','price_per_m2','snapshot_date']].merge(earlier,on='unit_key',how='left',validate='one_to_one')
        stable=merged.developer_key.eq(merged.developer_key_prior)&merged.developer_key.notna()&(merged.area_m2/merged.area_m2_prior-1).abs().le(.02)&merged.snapshot_date.gt(merged.snapshot_date_prior)
        ratio=merged.price_per_m2/merged.price_per_m2_prior; now[f'change_{days//7}w_pct']=(100*(ratio-1)).where(stable&ratio.between(.5,2)).to_numpy()
    return now


def peer_reference(frame,price='observed_asking_price_per_m2'):
    x=frame.copy(); x['size_band']=pd.cut(x.area_m2,[0,40,60,80,120,np.inf]); valid=x[price].between(5000,100000)&x.area_m2.between(15,250)
    for flag in ['latest_price_conflict','price_consistency_conflict']:
        if flag in x: valid &= ~x[flag]
    if 'source_age_days' in x: valid &= x.source_age_days.le(14)
    if 'developer_key' in x: valid &= x.developer_key.notna()
    sample=x[valid]; strata=sample.groupby(['district','size_band'],observed=True)[price].agg(['median','size']); strata=strata[strata['size']>=10]['median']
    key=pd.MultiIndex.from_frame(x[['district','size_band']]); ref=pd.Series(strata.reindex(key).to_numpy(),index=x.index)
    districts=sample.groupby('district')[price].agg(['median','size']); district= districts[districts['size']>=10]['median']
    return ref.fillna(x.district.map(district)).fillna(sample[price].median())


def score_components(frame,weight=.25):
    x=frame.copy(); ask=x.observed_asking_price_per_m2
    x['peer_reference']=peer_reference(x); x['cheap_price']=-ask; x['peer_gap']=1-ask/x.peer_reference
    x['point_gap']=1-ask/x.prediction; x['conservative_gap']=1-ask/x.lower_80; x['strong_gap']=1-ask/x.lower_90
    radius=np.log(x.prediction/x.lower_80); x['standardized_gap']=np.log(x.prediction/ask)/radius.where(radius.gt(0))
    markdown=(-x['change_4w_pct']/100).clip(lower=0,upper=.2).fillna(0)
    x['composite']=x.point_gap+weight*markdown-.03*x.valuation_mode.eq('district')-.01*x.source_age_days.gt(2)-.01*x.area_derived.astype(bool)
    return x


def screen(frame,local=True):
    frame=frame.copy(); ask=frame.observed_asking_price_per_m2; total=frame.observed_asking_price_pln
    frame['price_consistency_conflict']=total.gt(0)&((total/(ask*frame.area_m2)-1).abs()>.05)
    x=score_components(frame)
    x['total_price_reference']=total.where(total.gt(0),ask*x.area_m2); x['total_price_inferred']=~total.gt(0)
    x['price_consistency_conflict']=total.gt(0)&((total/(ask*x.area_m2)-1).abs()>.05)
    x['availability_verified']=False
    broad=ask.between(5000,100000)&x.area_m2.between(15,250)&x.developer_key.notna()&x.unit_key.notna()&x.source_age_days.le(14)&~x.latest_price_conflict&~x.price_consistency_conflict
    estimated=x.valuation_status.eq('estimated')&x.prediction.gt(0)&x.lower_90.gt(0)
    reliable=broad&estimated&x.explicit_apartment&x.valuation_mode.eq('geo')&x.usable_coordinates&~x.location_conflict&x.district.notna()&x.source_age_days.le(7)
    x['eligible_priority']=reliable
    if local:
        x['legacy_peer_reference']=x.peer_reference
        x['legacy_peer_gap']=x.peer_gap
        peers=active_reference(x)
        for column in peers:
            x['peer_'+column]=peers[column]
        x['peer_gap']=1-ask/x.peer_reference
        x['peer_method']=ACTIVE_SPEC
        x['peer_signal']=np.select(
            [~reliable|x.peer_reference.isna(), x.peer_gap.ge(.10)&x.point_gap.ge(0), x.peer_gap.ge(.10)],
            ['unavailable_reference','concordant','divergent'],
            default='no_signal')
    x['tier']=np.select([~broad,~estimated,~reliable,x.strong_gap.ge(0),x.conservative_gap.ge(0),x.point_gap.gt(0)],['excluded','unavailable_valuation','verify_first','strong_reference_gap','priority_inspection','watchlist'],default='market_comparison')
    flags={'invalid_price_or_area':~(ask.between(5000,100000)&x.area_m2.between(15,250)), 'unknown_developer':x.developer_key.isna(), 'conflicting_price':x.latest_price_conflict|x.price_consistency_conflict,'stale_source':x.source_age_days.gt(7),'unknown_apartment_type':~x.explicit_apartment,'no_geo_valuation':~x.valuation_mode.eq('geo'),'location_conflict':x.location_conflict,'area_inferred':x.area_derived,'total_inferred':x.total_price_inferred,'availability_unverified':~x.availability_verified}
    reason=np.repeat('',len(x)).astype(object)
    for label,flag in flags.items(): reason=np.where(flag,reason+label+'; ',reason)
    x['review_flags']=pd.Series(reason,index=x.index).str.rstrip('; ')
    # Distinct unit IDs may share an identical floorplan/price profile; retain all, diversify the visit list.
    profile=x[['developer_key','district','street','longitude','latitude']].astype(str).agg('|'.join,axis=1)+'|'+x.area_m2.round(2).astype(str)+'|'+ask.round(2).astype(str)
    x['comparison_profile']=profile; x['similar_offer_count']=profile.map(profile.value_counts())
    x['rank']=pd.Series(pd.NA,index=x.index,dtype='Int64')
    order=ranked(x[x.eligible_priority]); x.loc[order.index,'rank']=np.arange(1,len(order)+1)
    return x


def ranked(x,method='conservative_gap'):
    return x.sort_values([method,'change_4w_pct','unit_key'],ascending=[False,True,True],na_position='last',kind='stable')


def shortlist(x,limit=20,district=None,max_price=None,min_area=None,max_area=None,diversify=True,watchlist=False,peer_comparison=False,peer_context=False):
    tiers=['watchlist'] if watchlist else ['strong_reference_gap','priority_inspection']
    if peer_comparison or peer_context:
        signal='divergent' if peer_context else 'concordant'
        selection=x.peer_signal.eq(signal) if 'peer_signal' in x else x.peer_gap.ge(.10)
    else:
        selection=x.tier.isin(tiers)
    mask=x.eligible_priority & selection
    if district: mask &= x.district.eq(district)
    if max_price is not None: mask &= x.total_price_reference.le(max_price)
    if min_area is not None: mask &= x.area_m2.ge(min_area)
    if max_area is not None: mask &= x.area_m2.le(max_area)
    ordered=ranked(x[mask],'peer_gap' if peer_comparison or peer_context else 'conservative_gap'); selected=[]; projects={}; developers={}; profiles=set()
    for i,row in ordered.iterrows():
        developer=row.developer_key; project=(developer,str(row.project) if pd.notna(row.project) and str(row.project).strip() else str(row.street))
        if diversify and (projects.get(project,0)>=2 or developers.get(developer,0)>=4 or row.comparison_profile in profiles): continue
        selected.append(i); profiles.add(row.comparison_profile); projects[project]=projects.get(project,0)+1; developers[developer]=developers.get(developer,0)+1
        if len(selected)>=limit: break
    return ordered.loc[selected].copy()


