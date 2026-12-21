"""As-of weekly features, recorded repricing labels, and probability estimators."""
from dataclasses import dataclass
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier
from catboost import CatBoostClassifier

DISTANCES=[f'{x}_distance_km' for x in ['centre','train','metro','tram','bus','mall']]
BASE_NUMERIC=['log_price','log_area','source_age_days','explicit_apartment','area_derived','usable_coordinates','peer_log_gap','developer_stock',*['log_'+x for x in DISTANCES]]
HISTORY=['observations_to_date','consecutive_weeks','last_log_change','four_week_log_change','past_cut_count','developer_change_4w','developer_cut_share_4w','city_index_4w','market_cut_share']
CATEGORIES=['district']


def prepare_panel(raw,index):
    p=raw.copy(); p['week_end']=pd.to_datetime(p.week_end); p['snapshot_date']=pd.to_datetime(p.snapshot_date)
    assert not p.duplicated(['week_end','unit_key']).any()
    p=p[p.unit_key.notna() & p.developer_key.notna() & p.area_m2.between(15,250) & p.price_per_m2.between(5000,100000) & p.source_age_days.le(14) & ~p.latest_price_conflict].copy()
    p=p.sort_values(['unit_key','week_end']).reset_index(drop=True)
    p['district']=p.district.fillna('Unknown').astype(str); p['log_price']=np.log(p.price_per_m2); p['log_area']=np.log(p.area_m2)
    p['size_band']=pd.cut(p.area_m2,[0,40,60,80,120,np.inf],labels=False)
    peers=p.groupby(['week_end','district','size_band']).log_price.transform('median'); p['peer_log_gap']=p.log_price-peers
    p['developer_stock']=p.groupby(['week_end','developer_key']).unit_key.transform('size')
    for col in DISTANCES: p['log_'+col]=np.log1p(p[col].where(p[col]>=0))
    for col in ['explicit_apartment','area_derived','usable_coordinates']: p[col]=p[col].astype(float)
    group=p.groupby('unit_key',sort=False); previous_week=group.week_end.shift(); previous_price=group.log_price.shift(); previous_area=group.area_m2.shift(); previous_developer=group.developer_key.shift(); previous_snapshot=group.snapshot_date.shift()
    continuous=p.week_end.sub(previous_week).dt.days.eq(7)&p.developer_key.eq(previous_developer)&(p.area_m2/previous_area-1).abs().le(.02)
    p['observations_to_date']=group.cumcount()+1
    p['consecutive_weeks']=p.groupby([p.unit_key,(~continuous).cumsum()],sort=False).cumcount()+1
    valid_previous=continuous&p.snapshot_date.gt(previous_snapshot)
    p['last_log_change']=(p.log_price-previous_price).where(valid_previous)
    p['previous_cut']=p.last_log_change.le(np.log(.99)).where(p.last_log_change.notna()).astype(float)
    prior=p[['unit_key','week_end','log_price','area_m2','developer_key','snapshot_date']].copy(); prior.week_end+=pd.Timedelta(days=28)
    f=p[['unit_key','week_end']].merge(prior,on=['unit_key','week_end'],how='left',validate='one_to_one')
    stable=p.developer_key.eq(f.developer_key)&(p.area_m2/f.area_m2-1).abs().le(.02)&p.snapshot_date.gt(f.snapshot_date)
    p['four_week_log_change']=(p.log_price-f.log_price).where(stable)
    historical=p[['unit_key','week_end','previous_cut']].copy(); counts=np.zeros(len(p))
    for lag in range(4):
        shifted=historical.copy(); shifted.week_end+=pd.Timedelta(days=7*lag)
        values=p[['unit_key','week_end']].merge(shifted,on=['unit_key','week_end'],how='left',validate='one_to_one').previous_cut
        counts+=values.fillna(0).to_numpy()
    p['past_cut_count']=counts
    # Developer summaries are formed from observed previous-to-current price changes only.
    d=p.groupby(['developer_key','week_end']).agg(delta=('last_log_change','sum'),cuts=('previous_cut','sum'),observations=('last_log_change','count')).reset_index()
    rolling=d[['developer_key','week_end']].copy(); sums=np.zeros((len(d),3))
    for lag in range(4):
        shifted=d.copy(); shifted.week_end+=pd.Timedelta(days=7*lag)
        m=rolling.merge(shifted,on=['developer_key','week_end'],how='left',validate='one_to_one')
        sums+=m[['delta','cuts','observations']].fillna(0).to_numpy()
    d['developer_change_4w']=np.divide(sums[:,0],sums[:,2],out=np.full(len(d),np.nan),where=sums[:,2]>0)
    d['developer_cut_share_4w']=np.divide(sums[:,1],sums[:,2],out=np.full(len(d),np.nan),where=sums[:,2]>0)
    p=p.merge(d[['developer_key','week_end','developer_change_4w','developer_cut_share_4w']],on=['developer_key','week_end'],how='left',validate='many_to_one')
    idx=index[['week_end','published_4w_change_pct','decrease_share']].copy(); idx['week_end']=pd.to_datetime(idx.week_end); idx=idx.rename(columns={'published_4w_change_pct':'city_index_4w','decrease_share':'market_cut_share'})
    p=p.merge(idx,on='week_end',how='left',validate='many_to_one')
    return p


def label_panel(p,asof):
    future=p.loc[p.week_end.le(pd.Timestamp(asof)),['unit_key','week_end','developer_key','snapshot_date','area_m2','price_per_m2']]
    follow=np.zeros(len(p),dtype=int); distinct=np.zeros(len(p),dtype=int); min_ratio=np.full(len(p),np.inf)
    seen=[]
    for horizon in range(1,5):
        f=future.copy(); f.week_end-=pd.Timedelta(days=7*horizon)
        m=p[['unit_key','week_end']].merge(f,on=['unit_key','week_end'],how='left',validate='one_to_one')
        valid=p.developer_key.eq(m.developer_key)&(m.area_m2/p.area_m2-1).abs().le(.02)&m.snapshot_date.gt(p.snapshot_date)
        follow+=valid.to_numpy(dtype=int); min_ratio=np.minimum(min_ratio,np.where(valid,m.price_per_m2/p.price_per_m2,np.inf))
        dates=m.snapshot_date.where(valid).to_numpy(dtype='datetime64[ns]')
        new=valid.to_numpy(dtype=bool)
        for previous in seen:
            new &= dates!=previous
        distinct+=new.astype(int)
        seen.append(dates)
    p=p.copy(); p['followup_weeks']=follow; p['followup_state']=np.select([follow==4,follow==0],['complete','absent'],default='partial')
    p['label_available_date']=p.week_end+pd.Timedelta(days=28)
    mature=p.label_available_date.le(pd.Timestamp(asof))
    for name,threshold in [('cut_05',.005),('label',.01),('cut_2',.02)]: p[name]=pd.Series((min_ratio<=1-threshold).astype(float),index=p.index).where(mature)
    p['strict_observable']=mature & (p.followup_weeks.eq(4)|p.label.eq(1))
    p['distinct_followup_snapshots']=distinct
    p['full_distinct_followup']=mature & p.followup_weeks.eq(4) & p.distinct_followup_snapshots.eq(4)
    return p


@dataclass(frozen=True)
class Recipe:
    name:str
    method:str
    depth:int=0
    history:bool=True


RECIPES=[Recipe('global-rate','global'),Recipe('developer-prior','developer'),Recipe('logistic-static','logistic',history=False),Recipe('logistic-history','logistic'),Recipe('xgb-depth3','xgb',3),Recipe('xgb-depth5','xgb',5),Recipe('cat-depth4','cat',4),Recipe('cat-depth6','cat',6)]


class CutModel:
    def __init__(self,recipe): self.recipe=recipe

    def fit(self,frame):
        y=frame.label.astype(int); self.rate=float(y.mean()); self.known_units=set(frame.unit_key); self.known_developers=set(frame.developer_key)
        if self.recipe.method=='global': return self
        if self.recipe.method=='developer':
            aggregated=frame.groupby('developer_key').label.agg(['sum','size']); self.prior=(aggregated['sum']+100*self.rate)/(aggregated['size']+100); return self
        self.numeric=BASE_NUMERIC+(HISTORY if self.recipe.history else []); self.columns=self.numeric+CATEGORIES
        if self.recipe.method=='cat':
            self.model=CatBoostClassifier(iterations=350,depth=self.recipe.depth,learning_rate=.05,l2_leaf_reg=6,loss_function='Logloss',random_seed=42,thread_count=4,cat_features=CATEGORIES,verbose=False,allow_writing_files=False)
        else:
            numerical=Pipeline([('impute',SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True)),('scale',StandardScaler())]); transform=ColumnTransformer([('numeric',numerical,self.numeric),('category',OneHotEncoder(handle_unknown='ignore',sparse_output=False),CATEGORIES)],sparse_threshold=0)
            estimator=LogisticRegression(C=.1,max_iter=400,random_state=42) if self.recipe.method=='logistic' else XGBClassifier(n_estimators=300,max_depth=self.recipe.depth,learning_rate=.045,subsample=.85,colsample_bytree=.85,min_child_weight=10,reg_lambda=5,objective='binary:logistic',eval_metric='logloss',tree_method='hist',random_state=42,n_jobs=4,verbosity=0)
            self.model=Pipeline([('pre',transform),('model',estimator)])
        self.model.fit(frame[self.columns],y); return self

    def predict(self,frame):
        if self.recipe.method=='global': return np.full(len(frame),self.rate)
        if self.recipe.method=='developer': return frame.developer_key.map(self.prior).fillna(self.rate).to_numpy()
        return self.model.predict_proba(frame[self.columns])[:,1]


def logits(p):
    p=np.clip(p,1e-6,1-1e-6); return np.log(p/(1-p)).reshape(-1,1)


def calibrate(p,y):
    model=LogisticRegression(C=100,max_iter=1000); model.fit(logits(p),y); return model


def calibrated(model,p): return model.predict_proba(logits(p))[:,1]
