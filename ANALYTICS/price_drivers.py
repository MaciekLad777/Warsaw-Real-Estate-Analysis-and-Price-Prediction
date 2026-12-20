"""Stage 2: reproducible price-driver research, separate from production valuation."""
import argparse
import hashlib
import importlib.metadata
import json
import subprocess
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import shapely
import statsmodels.formula.api as smf
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
from shapely.geometry import shape

from ANALYTICS.geo_features import distance_features
from ANALYTICS.price_driver_models import (BASE_NUMERIC, DISTANCE_FEATURES, Experiment, add_model_features,
    evaluate, grouped_tree_shap, lasso_coefficients, make_pipeline, median_baseline, metric_values, paired_mae_interval)

ROOT = Path(__file__).resolve().parents[1]
DATE_MIN, DATE_MAX = '2023-01-01', '2025-12-31'


def path_sql(path):
    return "'"+path.as_posix().replace("'","''")+"'"


def save(out,name,df):
    df.to_csv(out/f'{name}.csv',index=False,encoding='utf-8')


def file_hash(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def write_json(path,value):
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False,default=str),encoding='utf-8')


def summarize_price(df,grouping):
    return df.groupby(grouping,observed=True,dropna=False).agg(
        records=('target_price_per_m2','size'),price_m2_median=('target_price_per_m2','median'),
        price_m2_q25=('target_price_per_m2',lambda s:s.quantile(.25)),price_m2_q75=('target_price_per_m2',lambda s:s.quantile(.75)),
        median_area_m2=('area_m2','median'),median_total_price=('price_pln','median')).reset_index()


def rcn_inputs(con,data,out):
    path=path_sql(data/'transactions.parquet')
    coverage=con.execute(f"""
        SELECT year(deed_date) AS year,count(*) AS records,
            count(*) FILTER(broad_eligible) AS broad_records,count(*) FILTER(strict_eligible) AS strict_records,
            count(*) FILTER(strict_eligible AND metro_distance_km IS NOT NULL) AS strict_geo_records,
            median(target_price_per_m2) FILTER(broad_eligible) AS broad_median_m2,
            median(target_price_per_m2) FILTER(strict_eligible) AS strict_median_m2
        FROM read_parquet({path}) WHERE valid_deed_date GROUP BY 1 ORDER BY 1
    """).df()
    coverage['strict_share_pct']=100*coverage.strict_records/coverage.records
    coverage['strict_geo_share_pct']=100*coverage.strict_geo_records/coverage.strict_records.replace(0,np.nan)
    save(out,'rcn_coverage_by_year',coverage)
    # The strict/geo intersection is restricted to mature, consistently covered years.
    df=con.execute(f"""
        SELECT transaction_key,deed_date,market,district,street,building,area_m2,price_pln,target_price_per_m2,
           rooms,floor,longitude,latitude,centre_distance_km,metro_distance_km,train_distance_km,
           tram_distance_km,bus_distance_km,mall_distance_km,strict_eligible,broad_eligible
        FROM read_parquet({path}) WHERE strict_eligible AND deed_date BETWEEN DATE '{DATE_MIN}' AND DATE '{DATE_MAX}'
          AND metro_distance_km IS NOT NULL AND district IS NOT NULL
        ORDER BY deed_date,transaction_key
    """).df()
    df['deed_date']=pd.to_datetime(df.deed_date)
    df['year']=df.deed_date.dt.year
    df['period']=df.deed_date.dt.to_period('M').astype(str)
    df=add_model_features(df,'deed_date')
    df['log_price']=np.log(df.target_price_per_m2)
    # Building-level clusters handle repeated units and common development/building shocks.
    address=df.street.notna()&df.building.notna()&df.street.str.strip().ne('')&df.building.str.strip().ne('')
    labels=df.district.astype(str)+'|'+df.street.fillna('').str.lower().str.strip()+'|'+df.building.fillna('').str.lower().str.strip()
    fallback=df.district.astype(str)+'|coord:'+df.latitude.round(5).astype(str)+'|'+df.longitude.round(5).astype(str)
    df['building_cluster']=labels.where(address,fallback)
    # Approximately 2 km square spatial blocks for held-away location stress testing.
    east=(df.longitude-21.0)*111.32*np.cos(np.radians(52.23)); north=(df.latitude-52.23)*111.32
    df['spatial_block']=np.floor(east/2).astype(int).astype(str)+'|'+np.floor(north/2).astype(int).astype(str)
    df['metro_band']=pd.cut(df.metro_distance_km,[-.001,.5,1,2,np.inf],labels=['<=0.5 km','0.5-1 km','1-2 km','>2 km'])
    save(out,'rcn_by_year_market',summarize_price(df,['year','market']))
    save(out,'rcn_by_district_2025',summarize_price(df[df.year.eq(2025)],['district','market']))
    save(out,'rcn_by_size_2025',summarize_price(df[df.year.eq(2025)],['size_band','market']))
    save(out,'rcn_by_metro_2025',summarize_price(df[df.year.eq(2025)],['metro_band','market']))
    save(out,'rcn_by_month_market',summarize_price(df,['period','market']))
    assert len(df)==df.transaction_key.nunique()
    return df,coverage


def conditional_effects(df,out):
    formula='log_price ~ log_area + C(market, Treatment(reference="secondary")) + C(district) + C(period) + '+' + '.join(DISTANCE_FEATURES)
    adjusted=smf.ols(formula,df).fit(cov_type='cluster',cov_kwds={'groups':df.building_cluster})
    specs=[('area_40_to_60','log_area',np.log(60/40),'40 to 60 m2'),
           ('metro_0.5_to_1.5km','log_metro_km',np.log1p(1.5)-np.log1p(.5),'0.5 to 1.5 km'),
           ('centre_3_to_6km','log_centre_km',np.log1p(6)-np.log1p(3),'3 to 6 km'),
           ('tram_0.2_to_0.8km','log_tram_km',np.log1p(.8)-np.log1p(.2),'0.2 to 0.8 km'),
           ('mall_0.5_to_2km','log_mall_km',np.log1p(2)-np.log1p(.5),'0.5 to 2 km'),
           ('primary_vs_secondary','C(market, Treatment(reference="secondary"))',1,'primary versus secondary')]
    effects=[]
    def effect(fit,name,term,delta,contrast,method,n):
        param=next((x for x in fit.params.index if x.endswith('[T.primary]')),None) if name=='primary_vs_secondary' else term
        beta=float(fit.params[param]); se=float(fit.bse[param]); scale=delta*beta; spread=1.96*abs(delta)*se
        return {'comparison':name,'contrast':contrast,'method':method,'n':n,'clusters':int(n_groups),
                'effect_pct':100*np.expm1(scale),'ci_low_pct':100*np.expm1(scale-spread),'ci_high_pct':100*np.expm1(scale+spread)}
    n_groups=df.building_cluster.nunique()
    for name,term,delta,label in specs:
        raw=smf.ols('log_price ~ '+term,df).fit(cov_type='cluster',cov_kwds={'groups':df.building_cluster})
        effects.append(effect(raw,name,term,delta,label,'Unadjusted',len(df)))
        effects.append(effect(adjusted,name,term,delta,label,'Adjusted',len(df)))
    for market in ('primary','secondary'):
        d=df[df.market.eq(market)]
        n_groups=d.building_cluster.nunique()
        fit=smf.ols('log_price ~ log_area + C(district) + C(period) + '+' + '.join(DISTANCE_FEATURES),d).fit(cov_type='cluster',cov_kwds={'groups':d.building_cluster})
        for name,term,delta,label in specs[:3]:
            effects.append(effect(fit,name,term,delta,label,f'Adjusted {market}',len(d)))
    rich=df[df.rooms.between(1,12)&df.floor.between(-2,50)].copy()
    n_groups=rich.building_cluster.nunique()
    rich_base=smf.ols(formula,rich).fit(cov_type='cluster',cov_kwds={'groups':rich.building_cluster})
    fit=smf.ols(formula+' + rooms + floor',rich).fit(cov_type='cluster',cov_kwds={'groups':rich.building_cluster})
    for term,delta,label in [('rooms',1,'2 to 3 reported rooms, fixed area'),('floor',4,'ground floor to fourth floor')]:
        effects.append(effect(fit,term,term,delta,label,'Adjusted RCN amenities',len(rich)))
    table=pd.DataFrame(effects);save(out,'hedonic_effects',table)
    return table,{'observations':len(df),'building_clusters':df.building_cluster.nunique(),'r_squared':float(adjusted.rsquared),
                  'formula':formula,'covariance':'building-cluster robust standard errors','rich_observations':len(rich),
                  'rich_baseline_r_squared_same_sample':float(rich_base.rsquared),'rich_r_squared':float(fit.rsquared)}


def correlations_and_pca(df,train,out):
    names=['target_price_per_m2','area_m2','rooms','floor','centre_distance_km','metro_distance_km','train_distance_km','tram_distance_km','bus_distance_km','mall_distance_km']
    corr=df[names].corr(method='spearman');corr.to_csv(out/'spearman_correlations.csv',index_label='feature')
    scaled=StandardScaler().fit_transform(train[DISTANCE_FEATURES]); pca=PCA().fit(scaled)
    variance=pd.DataFrame({'component':np.arange(1,len(DISTANCE_FEATURES)+1),'explained_variance_pct':100*pca.explained_variance_ratio_,
                           'cumulative_variance_pct':100*np.cumsum(pca.explained_variance_ratio_)})
    save(out,'distance_pca_variance',variance)
    loadings=pd.DataFrame(pca.components_.T,columns=[f'PC{i}' for i in variance.component],index=DISTANCE_FEATURES)
    loadings.to_csv(out/'distance_pca_loadings.csv',index_label='feature')
    vif=pd.DataFrame({'feature':DISTANCE_FEATURES,'vif':np.diag(np.linalg.pinv(np.corrcoef(scaled,rowvar=False)))})
    save(out,'distance_vif',vif)
    return {'components_for_90_pct':int(np.searchsorted(np.cumsum(pca.explained_variance_ratio_),.90)+1),
            'largest_vif':float(vif.vif.max()),'strongest_price_correlations':corr.target_price_per_m2.drop('target_price_per_m2').abs().nlargest(4).index.tolist()}


def rcn_experiments(df,out):
    train=df[df.year.eq(2023)].copy(); val=df[df.year.eq(2024)].copy(); test=df[df.year.eq(2025)].copy()
    b=tuple(BASE_NUMERIC); g=tuple(BASE_NUMERIC+DISTANCE_FEATURES);cat=('district','market')
    specs=[Experiment('Lasso district-time','lasso',b,cat),Experiment('Lasso + distances','lasso',g,cat),
           Experiment('Lasso + distance PCA','lasso',g,cat,True),Experiment('XGBoost district-time','xgboost',b,cat),
           Experiment('XGBoost + distances','xgboost',g,cat),Experiment('XGBoost + distances and coordinates','xgboost',g+('latitude','longitude'),cat)]
    metrics,models,predictions,tuning=evaluate(train,val,test,specs)
    save(out,'rcn_model_comparison',metrics);save(out,'rcn_lasso_alpha_search',tuning)
    pairs=[('District-size median','XGBoost + distances and coordinates'),
           ('XGBoost district-time','XGBoost + distances'),
           ('XGBoost + distances','XGBoost + distances and coordinates'),
           ('Lasso + distances','Lasso + distance PCA')]
    paired=[{'baseline':base,'candidate':candidate,**paired_mae_interval(test.target_price_per_m2,predictions[base],predictions[candidate],test.building_cluster)} for base,candidate in pairs]
    save(out,'rcn_paired_mae_comparison',pd.DataFrame(paired))
    coef=lasso_coefficients(*models['Lasso + distances']);save(out,'rcn_lasso_coefficients',coef)
    target_model='XGBoost + distances and coordinates'
    importance,sample,grouped,additivity=grouped_tree_shap(*models[target_model],test)
    save(out,'rcn_shap_importance',importance)
    sample=sample.copy();sample['shap_metro']=grouped['log_metro_km'];sample['shap_center']=grouped['log_centre_km']
    shap_bins=sample.groupby(['metro_band','market'],observed=True).agg(n=('shap_metro','size'),mean_shap_log_price=('shap_metro','mean'),median_distance_km=('metro_distance_km','median')).reset_index()
    save(out,'rcn_metro_shap_bins',shap_bins)
    heldout=[]; refit=pd.concat([train,val],ignore_index=True);seen=set(refit.building_cluster)
    for name,pred in predictions.items():
        for market in ('primary','secondary'):
            mask=test.market.eq(market).to_numpy();heldout.append({'experiment':name,'subgroup':market,**metric_values(test.target_price_per_m2.to_numpy()[mask],pred[mask])})
        mask=~test.building_cluster.isin(seen).to_numpy();heldout.append({'experiment':name,'subgroup':'previously unseen building key',**metric_values(test.target_price_per_m2.to_numpy()[mask],pred[mask])})
    save(out,'rcn_test_subgroups',pd.DataFrame(heldout))
    rows=[]
    for district,gdf in test.groupby('district'):
        mask=test.district.eq(district).to_numpy()
        for name in ('District-size median','Lasso + distances',target_model):
            rows.append({'district':district,'experiment':name,**metric_values(gdf.target_price_per_m2,predictions[name][mask])})
    save(out,'rcn_district_test_errors',pd.DataFrame(rows))
    # Stable deterministic held-away blocks are excluded from BOTH 2023 and 2024 fitting.
    def reserved(series):
        return series.map(lambda s:int(hashlib.sha256(s.encode()).hexdigest()[:8],16)%5==0)
    fit=refit[~reserved(refit.spatial_block)].copy();held=test[reserved(test.spatial_block)].copy()
    spec=next(x for x in specs if x.name==target_model); features=list(spec.numeric+spec.categorical)
    spatial=make_pipeline(spec);spatial.fit(fit[features],np.log(fit.target_price_per_m2));pred=np.exp(spatial.predict(held[features]))
    stress=pd.DataFrame([{'experiment':'District-size median','training_records':len(fit),'test_blocks':held.spatial_block.nunique(),**metric_values(held.target_price_per_m2,median_baseline(fit,held))},
                         {'experiment':target_model,'training_records':len(fit),'test_blocks':held.spatial_block.nunique(),**metric_values(held.target_price_per_m2,pred)}])
    save(out,'rcn_spatial_stress_test',stress)
    pca=correlations_and_pca(df,train,out)
    return {'train_2023':len(train),'validation_2024':len(val),'test_2025':len(test),'test_unseen_building_records':int((~test.building_cluster.isin(seen)).sum()),
       'best_validation':metrics[metrics.split.eq('validation')].sort_values('mae_pln_m2').iloc[0].to_dict(),
       'best_test_descriptive':metrics[metrics.split.eq('test')].sort_values('mae_pln_m2').iloc[0].to_dict(),
       'shap_model':target_model,'shap_sample':len(sample),'shap_max_additivity_error':additivity,'pca':pca}


def legacy_inputs(out):
    raw_dir=ROOT/'RAW_DATA'; frames=[]
    for path in sorted(raw_dir.glob('apartments_pl_*.csv')):
        raw=pd.read_csv(path,low_memory=False,dtype={'id':str}); raw=raw[raw.city.eq('warszawa')].copy()
        raw['listing_month']=pd.Timestamp('-'.join(path.stem.split('_')[-2:])+'-01')
        frames.append(raw)
    raw=pd.concat(frames,ignore_index=True)
    total=len(raw); raw['price_pln']=pd.to_numeric(raw.price,errors='coerce');raw['area_m2']=pd.to_numeric(raw.squareMeters,errors='coerce')
    raw['target_price_per_m2']=raw.price_pln/raw.area_m2
    valid=raw.id.notna()&raw.id.str.strip().ne('')&raw.area_m2.between(10,500)&raw.target_price_per_m2.between(2000,100000)&raw.latitude.between(52.0,52.5)&raw.longitude.between(20.7,21.4)
    eligible=raw[valid].copy().sort_values(['listing_month','id'])
    first=eligible.drop_duplicates('id',keep='first').copy()
    original_features=json.loads((ROOT/'live_data/warsaw_districts_prg.geojson').read_text(encoding='utf-8'))['features']
    first['district']=None
    for feature in original_features:
        coords=first.district.isna()&shapely.intersects_xy(shape(feature['geometry']),first.longitude.to_numpy(),first.latitude.to_numpy())
        first.loc[coords,'district']=feature['properties']['nazwaJednostki'].removesuffix(' - dzielnica')
    first=first.dropna(subset=['district']).copy()
    points=first[['longitude','latitude']].drop_duplicates(); geo,meta=distance_features(points,raw_dir)
    first=first.merge(geo,on=['longitude','latitude'],how='left',validate='many_to_one')
    first=add_model_features(first,'listing_month')
    year=pd.to_numeric(first.buildYear,errors='coerce');first['building_age']= (first.listing_month.dt.year-year).where(year.between(1800,first.listing_month.dt.year+5))
    for column in ('rooms','floor','floorCount','poiCount','schoolDistance','clinicDistance','postOfficeDistance','kindergartenDistance','restaurantDistance','collegeDistance','pharmacyDistance'):
        first[column]=pd.to_numeric(first[column],errors='coerce')
        if 'Distance' in column: first[column]=np.log1p(first[column].where(first[column].ge(0)))
    for field,lower,upper in [('rooms',1,15),('floor',-2,80),('floorCount',0,80),('poiCount',0,10000)]:
        first[field]=first[field].where(first[field].between(lower,upper))
    first['floor']=first.floor.where(first.floorCount.isna() | first.floor.le(first.floorCount))
    rich_categories=['type','ownership','buildingMaterial','condition','hasParkingSpace','hasBalcony','hasElevator','hasSecurity','hasStorageRoom']
    for name in rich_categories: first[name]=first[name].astype('string').fillna('Unknown').astype(str)
    pre=pd.read_csv(ROOT/'PREPROCESSED_DATA/Preprocesed_data.csv',usecols=['SquareMeterPrice'])
    save(out,'legacy_by_month',summarize_price(first,['listing_month']))
    return first,{'raw_warsaw_observations':total,'eligible_raw_observations':len(eligible),'repeat_observations_removed':len(eligible)-eligible.id.nunique(),
                  'first_identified_with_district':len(first),'legacy_preprocessed_observations':len(pre),'legacy_preprocessed_median_price_m2':float(pre.SquareMeterPrice.median()),
                  'transport_reference_holdout_mae_km':meta['center']['holdout_mae_km']},rich_categories


def legacy_experiments(df,out,rich_categories):
    train=df[df.listing_month<=pd.Timestamp('2024-02-01')];val=df[df.listing_month.between('2024-03-01','2024-04-01')];test=df[df.listing_month>=pd.Timestamp('2024-05-01')]
    assert len(set(train.id)&set(test.id))==0
    core=tuple(BASE_NUMERIC+DISTANCE_FEATURES+['latitude','longitude']);cat=('district',)
    rich=core+('rooms','floor','floorCount','building_age','poiCount','schoolDistance','clinicDistance','postOfficeDistance','kindergartenDistance','restaurantDistance','collegeDistance','pharmacyDistance')
    rich_cat=cat+tuple(rich_categories)
    specs=[Experiment('Legacy Lasso core','lasso',core,cat),Experiment('Legacy Lasso rich','lasso',rich,rich_cat),
           Experiment('Legacy XGBoost core','xgboost',core,cat),Experiment('Legacy XGBoost rich','xgboost',rich,rich_cat)]
    metrics,models,predictions,tuning=evaluate(train,val,test,specs,include_market=False)
    save(out,'legacy_feature_ablation',metrics);save(out,'legacy_lasso_alpha_search',tuning)
    # Rounded location pairs are an approximate legacy building cluster, since no official building key is available.
    clusters=test.latitude.round(4).astype(str)+'|'+test.longitude.round(4).astype(str)
    pairs=[('Legacy Lasso core','Legacy Lasso rich'),('Legacy XGBoost core','Legacy XGBoost rich')]
    paired=[{'baseline':base,'candidate':candidate,**paired_mae_interval(test.target_price_per_m2,predictions[base],predictions[candidate],clusters)} for base,candidate in pairs]
    save(out,'legacy_paired_mae_comparison',pd.DataFrame(paired))
    importance,sample,_,error=grouped_tree_shap(*models['Legacy XGBoost rich'],test)
    save(out,'legacy_shap_importance',importance);save(out,'legacy_lasso_coefficients',lasso_coefficients(*models['Legacy Lasso rich']))
    fields=list(rich)+list(rich_cat)
    availability=pd.DataFrame({'feature':fields,'sample_records':len(df),'nonmissing_pct':[100*df[c].notna().mean() if c not in rich_categories else 100*df[c].ne('Unknown').mean() for c in fields]})
    save(out,'legacy_feature_availability',availability)
    return {'train_distinct_listings':len(train),'validation_distinct_listings':len(val),'test_distinct_listings':len(test),
            'shap_sample':len(sample),'shap_max_additivity_error':error}


def current_offer_context(con,data,out):
    weekly=path_sql(data/'weekly_offers.parquet')
    table=con.execute(f"""SELECT week_end,coalesce(district,'Unknown') AS district,count(*) AS candidates,
          median(price_per_m2) AS median_asking_m2,median(area_m2) AS median_area_m2,
          count(*) FILTER(explicit_apartment) AS explicitly_residential,
          count(*) FILTER(reported_status_present) AS availability_status_present,
          count(*) FILTER(area_derived) AS area_derived FROM read_parquet({weekly})
          WHERE week_end IN (DATE '2025-12-28',(SELECT max(week_end) FROM read_parquet({weekly}))) GROUP BY 1,2 ORDER BY 1,2""").df()
    save(out,'developer_offer_snapshots',table)
    return int(table.loc[table.week_end.eq(table.week_end.max()),'candidates'].sum())


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--data',type=Path,required=True);ap.add_argument('--out',type=Path,required=True)
    args=ap.parse_args();data=args.data.resolve();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((data/'manifest.json').read_text(encoding='utf-8'))
    for f in manifest['files']:
        assert file_hash(data/f['file'])==f['sha256'],f"Input hash mismatch: {f['file']}"
    con=duckdb.connect();con.execute("SET memory_limit='1GB'");con.execute("SET threads=4")
    df,coverage=rcn_inputs(con,data,out)
    print(f'RCN explanatory population: {len(df):,}',flush=True)
    effects,hedonic=conditional_effects(df,out)
    experiments=rcn_experiments(df,out)
    legacy,legacy_profile,legacy_categories=legacy_inputs(out)
    print(f'Legacy distinct first-observed listings: {len(legacy):,}',flush=True)
    legacy_models=legacy_experiments(legacy,out,legacy_categories)
    current_count=current_offer_context(con,data,out)
    preprocessed={'source':'original 2023–24 listing extracts; separate asking-price research',**legacy_profile,**legacy_models}
    summary={'data_revision':manifest['data_revision'],'foundation_code_revision':manifest['code_revision'],
        'analysis_code_revision':subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip(),
        'input_hashes':{f['file']:f['sha256'] for f in manifest['files']},'as_of':manifest['as_of'],
        'analysis_period':{'rcn_from':DATE_MIN,'rcn_to':DATE_MAX,'strict_geo_records':len(df),
                           'market_counts':df.market.value_counts().to_dict(),'districts':int(df.district.nunique())},
        'hedonic_model':hedonic,'rcn_experiments':experiments,'legacy':preprocessed,'latest_developer_candidates':current_count,
        'model_use':'Exploratory historical price-driver experiments; no fitted production valuation model published.',
        'runtime_versions':{name:importlib.metadata.version(name) for name in ['pandas','numpy','duckdb','scikit-learn','xgboost','statsmodels','shapely','scipy']}}
    write_json(out/'summary.json',summary);con.close();print(json.dumps(summary,ensure_ascii=False,default=str,indent=2),flush=True)

if __name__=='__main__':
    main()
