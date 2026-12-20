"""Controlled exploratory valuation experiments; no fitted production model is published."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Lasso
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import DMatrix, XGBRegressor

ALPHAS = (0.0005, 0.001, 0.003, 0.01)
SEED = 42
DISTANCE_FEATURES = ['log_centre_km','log_metro_km','log_train_km','log_tram_km','log_bus_km','log_mall_km']
BASE_NUMERIC = ['log_area','year_index','month_sin','month_cos']


@dataclass(frozen=True)
class Experiment:
    name: str
    algorithm: str
    numeric: tuple[str, ...]
    categorical: tuple[str, ...]
    pca: bool = False


def add_model_features(df, date_column):
    out = df.copy()
    observed = pd.to_datetime(out[date_column])
    out['year_index'] = (observed-pd.Timestamp('2023-01-01')).dt.days/365.25
    out['month_sin'] = np.sin(2*np.pi*observed.dt.month/12)
    out['month_cos'] = np.cos(2*np.pi*observed.dt.month/12)
    out['log_area'] = np.log(out.area_m2)
    out['size_band'] = pd.cut(out.area_m2,[0,40,60,80,np.inf],labels=['<=40','40-60','60-80','>80'],include_lowest=True).astype('string')
    for name in ['centre','metro','train','tram','bus','mall']:
        out[f'log_{name}_km'] = np.log1p(out[f'{name}_distance_km'].where(out[f'{name}_distance_km']>=0))
    return out


def make_pipeline(spec, alpha=0.001):
    cat = Pipeline([('fill',SimpleImputer(strategy='constant',fill_value='Unknown')),
                    ('onehot',OneHotEncoder(handle_unknown='ignore',sparse_output=False))])
    regular_numeric = [f for f in spec.numeric if not (spec.pca and f in DISTANCE_FEATURES)]
    transformers = [('numeric',Pipeline([('fill',SimpleImputer(strategy='median')),('scale',StandardScaler())]),regular_numeric),
                    ('category',cat,list(spec.categorical))]
    if spec.pca:
        transformers.append(('distance_pca',Pipeline([('fill',SimpleImputer(strategy='median')),('scale',StandardScaler()),
                                                       ('pca',PCA(n_components=.90,svd_solver='full'))]),DISTANCE_FEATURES))
    preprocessor = ColumnTransformer(transformers,sparse_threshold=0)
    if spec.algorithm=='lasso':
        model = Lasso(alpha=alpha,max_iter=15000,selection='cyclic')
    else:
        model = XGBRegressor(n_estimators=300,max_depth=5,learning_rate=.05,subsample=.85,colsample_bytree=.85,
                             min_child_weight=5,reg_lambda=3,objective='reg:squarederror',tree_method='hist',
                             random_state=SEED,n_jobs=4,verbosity=0)
    return Pipeline([('preprocess',preprocessor),('model',model)])


def metric_values(actual,predicted):
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    return {'n':len(actual),'mae_pln_m2':mean_absolute_error(actual,predicted),
            'rmse_pln_m2':float(np.sqrt(mean_squared_error(actual,predicted))),
            'median_ape_pct':float(100*np.median(np.abs(actual-predicted)/actual)),
            'signed_bias_pln_m2':float(np.mean(predicted-actual)),
            'r2':r2_score(actual,predicted)}


def paired_mae_interval(actual,baseline,candidate,clusters,replicates=1000):
    """Paired cluster bootstrap of the held-out MAE difference, conditional on fitted models."""
    actual=np.asarray(actual,dtype=float)
    baseline_error=np.abs(actual-np.asarray(baseline,dtype=float))
    candidate_error=np.abs(actual-np.asarray(candidate,dtype=float))
    difference=candidate_error-baseline_error
    index,unique=pd.factorize(clusters,sort=True)
    if np.any(index<0):
        raise ValueError('Bootstrap cluster keys must be present')
    count=np.bincount(index)
    delta=np.bincount(index,weights=difference)
    rng=np.random.default_rng(SEED)
    draws=np.empty(replicates)
    for i in range(replicates):
        selected=rng.integers(0,len(unique),size=len(unique))
        draws[i]=delta[selected].sum()/count[selected].sum()
    low,high=np.quantile(draws,[.025,.975])
    return {'records':len(actual),'clusters':len(unique),'bootstrap_replicates':replicates,
            'baseline_mae_pln_m2':float(baseline_error.mean()),'candidate_mae_pln_m2':float(candidate_error.mean()),
            'candidate_minus_baseline_mae':float(difference.mean()),'ci_low_pln_m2':float(low),'ci_high_pln_m2':float(high),
            'relative_mae_change_pct':float(100*difference.mean()/baseline_error.mean())}


def median_baseline(train,evaluation,include_market=True):
    prediction = pd.Series(np.nan,index=evaluation.index,dtype=float)
    levels = [['district','market','size_band'],['district','market'],['district']] if include_market else [['district','size_band'],['district']]
    for fields in levels:
        grouped = train.groupby(fields,observed=True).target_price_per_m2.agg(['median','size'])
        grouped = grouped[grouped['size']>=10]['median']
        if len(fields)==1:
            mapped = evaluation[fields[0]].map(grouped)
        else:
            mapped = pd.Series(grouped.reindex(pd.MultiIndex.from_frame(evaluation[fields])).to_numpy(),index=evaluation.index)
        prediction = prediction.fillna(mapped)
    return prediction.fillna(train.target_price_per_m2.median()).to_numpy()


def evaluate(train,val,test,specs,include_market=True):
    result=[]; selected={}; predictions={}; tuning=[]
    refit = pd.concat([train,val],ignore_index=True)
    base_val=median_baseline(train,val,include_market);base_test=median_baseline(refit,test,include_market)
    for split,data,pred in [('validation',val,base_val),('test',test,base_test)]:
        result.append({'experiment':'District-size median','split':split,'alpha':None,**metric_values(data.target_price_per_m2,pred)})
    predictions['District-size median']=base_test
    for spec in specs:
        features=list(spec.numeric+spec.categorical)
        assert 'target_price_per_m2' not in features and 'price_pln' not in features and 'SquareMeterPrice' not in features
        if spec.algorithm=='lasso':
            candidates=[]
            for alpha in ALPHAS:
                pipe=make_pipeline(spec,alpha)
                pipe.fit(train[features],np.log(train.target_price_per_m2))
                pred=np.exp(pipe.predict(val[features]))
                error=mean_absolute_error(val.target_price_per_m2,pred)
                candidates.append((error,alpha))
                tuning.append({'experiment':spec.name,'alpha':alpha,'validation_mae_pln_m2':error})
            _,alpha=min(candidates)
        else:
            alpha=None
        exploratory=make_pipeline(spec,alpha or .001)
        exploratory.fit(train[features],np.log(train.target_price_per_m2))
        val_pred=np.exp(exploratory.predict(val[features]))
        result.append({'experiment':spec.name,'split':'validation','alpha':alpha,**metric_values(val.target_price_per_m2,val_pred)})
        final=make_pipeline(spec,alpha or .001)
        final.fit(refit[features],np.log(refit.target_price_per_m2))
        test_pred=np.exp(final.predict(test[features]))
        result.append({'experiment':spec.name,'split':'test','alpha':alpha,**metric_values(test.target_price_per_m2,test_pred)})
        selected[spec.name]=(spec,final)
        predictions[spec.name]=test_pred
        print(f'{spec.name}: validation MAE {result[-2]["mae_pln_m2"]:,.0f}, test MAE {result[-1]["mae_pln_m2"]:,.0f}',flush=True)
    return pd.DataFrame(result),selected,predictions,pd.DataFrame(tuning)


def lasso_coefficients(spec,pipe):
    pre=pipe.named_steps['preprocess']; model=pipe.named_steps['model']
    names=pre.get_feature_names_out()
    return pd.DataFrame({'transformed_feature':names,'coefficient_log_price':model.coef_,
                         'absolute_coefficient':np.abs(model.coef_)}).sort_values('absolute_coefficient',ascending=False)


def grouped_tree_shap(spec,pipe,test,sample_size=2500):
    sample=test.sample(min(sample_size,len(test)),random_state=SEED)
    pre=pipe.named_steps['preprocess']; model=pipe.named_steps['model']
    features=list(spec.numeric+spec.categorical)
    matrix=pre.transform(sample[features])
    booster=model.get_booster()
    contributions=booster.predict(DMatrix(matrix),pred_contribs=True,approx_contribs=False)
    transformed=pre.get_feature_names_out()
    assert contributions.shape[1]==len(transformed)+1
    grouped={}
    for i,name in enumerate(transformed):
        prefix,feature=name.split('__',1)
        if prefix=='category':
            feature=next((x for x in sorted(spec.categorical,key=len,reverse=True) if feature.startswith(x+'_')),feature)
        grouped[feature]=grouped.get(feature,0)+contributions[:,i]
    predicted=model.predict(matrix)
    additive_error=float(np.max(np.abs(contributions.sum(axis=1)-predicted)))
    assert additive_error<1e-3, 'TreeSHAP failed additivity on model log-price scale'
    importance=pd.DataFrame({'feature':list(grouped),'mean_abs_shap_log_price':[np.mean(np.abs(c)) for c in grouped.values()],
                             'mean_shap_log_price':[np.mean(c) for c in grouped.values()]})
    importance=importance.sort_values('mean_abs_shap_log_price',ascending=False).reset_index(drop=True)
    return importance,sample,grouped,additive_error
