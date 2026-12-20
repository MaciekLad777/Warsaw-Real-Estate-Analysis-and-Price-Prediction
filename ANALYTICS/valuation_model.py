"""Transaction-equivalent valuation models and their feature boundary."""
from dataclasses import dataclass
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import Lasso, Ridge
from sklearn.pipeline import Pipeline
from xgboost import XGBRegressor, DMatrix
from catboost import CatBoostRegressor, Pool
from .price_driver_models import DISTANCE_FEATURES, add_model_features, median_baseline

CAT = ['district', 'market']
DISTANCES = [f'{name}_distance_km' for name in ('centre','metro','train','tram','bus','mall')]
CORE = ['valuation_date','market','area_m2','district','longitude','latitude',*DISTANCES]


def features(data):
    out = add_model_features(data[CORE], 'valuation_date')
    out['month'] = pd.to_datetime(out.valuation_date).dt.to_period('M').astype(str)
    out['month_market'] = out.market.astype(str) + '/' + out.month
    out['district_market'] = out.district.astype(str) + '/' + out.market.astype(str)
    out[CAT] = out[CAT].astype(str)
    return out


def geo_available(data):
    return data[['longitude','latitude',*DISTANCES]].notna().all(axis=1)


def preprocess(numeric, categories):
    return ColumnTransformer([('numeric', StandardScaler(), numeric),
                              ('category', OneHotEncoder(handle_unknown='ignore', sparse_output=False), categories)],
                             sparse_threshold=0)


@dataclass(frozen=True)
class Recipe:
    name: str
    algorithm: str
    adjustment: str = 'direct'
    depth: int = 0
    coordinates: bool = False
    separate: bool = False
    alpha: float = .001


RECIPES = [Recipe('median','median'), Recipe('lasso','lasso'), Recipe('lasso-flat','lasso','flat'),
           Recipe('lasso-trend','lasso','trend'), Recipe('xgb-direct','xgb','direct',4),
           Recipe('xgb-flat','xgb','flat',4), Recipe('xgb-trend','xgb','trend',4),
           Recipe('xgb-trend-deep','xgb','trend',6), Recipe('cat-direct','cat','direct',5),
           Recipe('cat-flat','cat','flat',5), Recipe('cat-trend','cat','trend',5),
           Recipe('cat-trend-deep','cat','trend',7), Recipe('cat-trend-coordinates','cat','trend',5,True),
           Recipe('cat-trend-separate','cat','trend',5,False,True)]


class MarketLevel:
    def fit(self, x, y):
        cols = ['log_area','district_market','month_market']
        model = Pipeline([('pre', preprocess(['log_area'],cols[1:])), ('model', Ridge(alpha=8))])
        model.fit(x[cols], y)
        self.levels = {}
        for market, group in x.groupby('market'):
            months = sorted(group.month.unique())
            ref = pd.DataFrame({'log_area':np.log(50), 'district_market':group.district_market.mode().iloc[0],
                                'month_market':[f'{market}/{m}' for m in months]})
            time = np.array([pd.Period(m).ordinal for m in months])
            self.levels[market] = (time, model.predict(ref))
        return self

    def predict(self, x, adjustment):
        output = np.zeros(len(x))
        for market, (time, value) in self.levels.items():
            mask = x.market.to_numpy() == market
            months = np.array([pd.Period(m).ordinal for m in x.loc[mask,'month']])
            level = np.interp(months,time,value)
            if adjustment == 'trend':
                t, v = time[-6:], value[-6:]
                slopes = [(v[j]-v[i])/(t[j]-t[i]) for i in range(len(t)) for j in range(i+1,len(t))]
                slope = np.clip(np.median(slopes),-.02,.02) if slopes else 0
                level += np.maximum(months-time[-1],0)*slope
            output[mask] = level
        return output


class ValuationModel:
    def __init__(self, recipe, mode):
        self.recipe, self.mode = recipe, mode

    def fit(self, data):
        x = features(data)
        y = np.log(data.target_price_per_m2.to_numpy())
        if self.recipe.algorithm == 'median':
            self.medians = x.assign(target_price_per_m2=data.target_price_per_m2.to_numpy())[['district','market','size_band','target_price_per_m2']]
            return self
        self.numeric = ['log_area','month_sin','month_cos']
        if self.recipe.adjustment == 'direct':
            self.numeric.append('year_index')
        if self.mode == 'geo':
            self.numeric.extend(DISTANCE_FEATURES)
            if self.recipe.coordinates:
                self.numeric.extend(['latitude','longitude'])
        self.columns = self.numeric + CAT
        self.level = None
        if self.recipe.adjustment != 'direct':
            self.level = MarketLevel().fit(x,y)
            y = y - self.level.predict(x,self.recipe.adjustment)
        self.models = {}
        for key in (sorted(x.market.unique()) if self.recipe.separate else ['all']):
            mask = x.market.eq(key).to_numpy() if key != 'all' else np.ones(len(x),dtype=bool)
            if self.recipe.algorithm == 'cat':
                model = CatBoostRegressor(iterations=350,depth=self.recipe.depth, learning_rate=.055,
                                          l2_leaf_reg=5,loss_function='RMSE',random_seed=42,thread_count=4,
                                          cat_features=CAT,verbose=False,allow_writing_files=False)
            else:
                estimator = Lasso(alpha=self.recipe.alpha,max_iter=10000) if self.recipe.algorithm == 'lasso' else XGBRegressor(
                    n_estimators=300,max_depth=self.recipe.depth,learning_rate=.05,subsample=.85,colsample_bytree=.85,
                    min_child_weight=5,reg_lambda=3,tree_method='hist',random_state=42,n_jobs=4,verbosity=0)
                model = Pipeline([('pre',preprocess(self.numeric,CAT)),('model',estimator)])
            model.fit(x.loc[mask,self.columns],y[mask]); self.models[key] = model
        return self

    def predict(self,data):
        x = features(data)
        if self.recipe.algorithm == 'median':
            return median_baseline(self.medians,x)
        pred = self.level.predict(x,self.recipe.adjustment) if self.level else np.zeros(len(x))
        for key, model in self.models.items():
            mask = x.market.eq(key).to_numpy() if key != 'all' else np.ones(len(x),dtype=bool)
            if mask.any():
                pred[mask] += model.predict(x.loc[mask,self.columns])
        return np.exp(pred)

    def explain(self,data):
        x = features(data)
        if self.recipe.algorithm == 'median':
            return pd.DataFrame({'reference_log_price':np.log(self.predict(data))})
        rows = []
        for pos in range(len(x)):
            frame = x.iloc[[pos]][self.columns]
            model = self.models[x.market.iloc[pos] if self.recipe.separate else 'all']
            if self.recipe.algorithm == 'cat':
                v = model.get_feature_importance(Pool(frame,cat_features=CAT),type='ShapValues')[0]
                names = self.columns
            else:
                pre = model.named_steps['pre']; estimator = model.named_steps['model']; matrix = pre.transform(frame)
                names = [name.split('__',1)[1] for name in pre.get_feature_names_out()]
                if self.recipe.algorithm == 'xgb':
                    v = estimator.get_booster().predict(DMatrix(matrix),pred_contribs=True)[0]
                else:
                    v = np.r_[matrix[0]*estimator.coef_,estimator.intercept_]
            result = {'reference_log_price':float(v[-1]),'market_time_level':float(self.level.predict(x.iloc[[pos]],self.recipe.adjustment)[0]) if self.level else 0.}
            for name, value in zip(names,v[:-1]):
                feature = next((c for c in CAT if name.startswith(c+'_')),name)
                result[feature] = result.get(feature,0.)+float(value)
            rows.append(result)
        out = pd.DataFrame(rows).fillna(0)
        np.testing.assert_allclose(out.sum(axis=1),np.log(self.predict(data)),atol=.002)
        return out
