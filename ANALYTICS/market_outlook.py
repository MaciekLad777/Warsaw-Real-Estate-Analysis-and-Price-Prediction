"""Small-sample walk-forward matched-index forecasts; publish only validated horizons."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

METHODS=['no-change','mean-drift','momentum','ewma','ar1','ridge']


def direction(x): return np.where(x>.1,1,np.where(x<-.1,-1,0))


def metrics(g):
    e=g.prediction-g.actual; return {'n':len(g),'mae_pp':float(e.abs().mean()),'rmse_pp':float(np.sqrt((e**2).mean())),'bias_pp':float(e.mean()),'direction_accuracy':float((direction(g.prediction)==direction(g.actual)).mean())}


def forecast_frame(index,h):
    """Complete Sunday calendar; targets require a continuous supported segment."""
    w=index.copy(); w['week_end']=pd.to_datetime(w.week_end)
    if w.week_end.duplicated().any() or not w.week_end.dt.dayofweek.eq(6).all():
        raise ValueError('Forecast input requires unique Sunday dates')
    w=w.set_index('week_end').sort_index().reindex(pd.date_range(w.week_end.min(),w.week_end.max(),freq='W-SUN'))
    w.index.name='week_end'; w=w.reset_index()
    valid=w.published_index.gt(0)&w.segment.notna()
    w['log_return']=np.log(w.published_index.where(valid)/w.published_index.shift(1)).where(valid&valid.shift(1,fill_value=False)&w.segment.eq(w.segment.shift(1)))
    w['last_return']=w.log_return; w['four_return']=w.log_return.rolling(4).sum(); w['eight_return']=w.log_return.rolling(8).sum()
    w['cut_share']=w.decrease_share
    continuous=valid.copy()
    for step in range(1,h+1):
        continuous &= valid.shift(-step,fill_value=False)&w.segment.eq(w.segment.shift(-step))
    w['target']=(100*(w.published_index.shift(-h)/w.published_index-1)).where(continuous)
    return w


def forecast(w,i,h,method):
    current=w.iloc[i]
    if pd.isna(current.segment) or ('published_index' in current and not current.published_index>0): return np.nan
    history=w.iloc[:i+1]; valid=history.segment.eq(current.segment)
    if 'published_index' in history: valid &= history.published_index.gt(0)
    invalid=np.flatnonzero(~valid.to_numpy())
    history=history.iloc[invalid[-1]+1:] if len(invalid) else history
    r=history.log_return.dropna()
    if method!='no-change' and len(r)<max(h,2): return np.nan
    if method=='no-change': return 0.
    if method=='mean-drift': return 100*np.expm1(h*r.mean())
    if method=='half-drift': return 100*np.expm1(.5*h*r.mean())
    if method=='median-drift': return 100*np.expm1(h*r.median())
    if method=='recent13-drift': return 100*np.expm1(h*r.tail(13).mean())
    if method=='momentum': return 100*np.expm1(r.tail(h).sum())
    if method=='ewma': return 100*np.expm1(h*r.ewm(span=8,adjust=False).mean().iloc[-1])
    if method=='ar1':
        model=Ridge(alpha=1e-5).fit(r.iloc[:-1].to_numpy().reshape(-1,1),r.iloc[1:]); value=r.iloc[-1]; predictions=[]
        for _ in range(h): value=float(model.predict([[value]])[0]); predictions.append(value)
        return 100*np.expm1(sum(predictions))
    if method!='ridge': raise ValueError(f'Unknown forecast recipe: {method}')
    fields=['last_return','four_return','eight_return','cut_share','increase_share']
    if current[fields].isna().any(): return np.nan
    train=w.iloc[:i-h+1]; train=train[train.segment.eq(current.segment)].dropna(subset=fields+['target'])
    if len(train)<12:return np.nan
    model=make_pipeline(StandardScaler(),Ridge(alpha=10)); model.fit(train[fields],train.target); return float(model.predict(current[fields].to_frame().T.astype(float))[0])


def block_boot(g,h):
    diff=(g.prediction-g.actual).abs().to_numpy()-g.actual.abs().to_numpy(); n=len(diff); rng=np.random.default_rng(42); blocks=np.array([diff[(np.arange(h)+i)%n] for i in range(n)]); ix=rng.integers(0,n,(2000,int(np.ceil(n/h)))); draws=blocks[ix].reshape(2000,-1)[:,:n].mean(axis=1); return [float(v) for v in np.quantile(draws,[.025,.975])]


def matched_forecasts(frame,methods):
    valid=frame[frame.actual.notna()&frame.prediction.notna()]
    support=valid.groupby('origin').method.nunique()
    return valid[valid.origin.isin(support[support.eq(len(methods))].index)]


def calendar_phase_metrics(pair,h,anchor):
    rows=[]
    for phase in range(h):
        part=pair[((pair.origin-anchor).dt.days//7)%h==phase]
        if part.empty: continue
        error=(part.prediction-part.actual).abs().mean()
        baseline=part.actual.abs().mean()
        rows.append({'horizon':h,'phase':phase,'n':len(part),'mae_pp':float(error),
                     'flat_mae_pp':float(baseline),'skill':float(1-error/baseline) if baseline>0 else np.nan})
    return rows


def main(path,out):
    out.mkdir(parents=True,exist_ok=True); index=pd.read_csv(path,parse_dates=['week_end'])
    all_rows=[]; metrics_rows=[]; releases=[]
    for h in [4,8]:
        w=forecast_frame(index,h)
        rows=[]
        for i in range(20,len(w)):
            origin=w.week_end.iloc[i]
            for method in METHODS:
                prediction=forecast(w,i,h,method); rows.append({'horizon':h,'origin':origin,'target_date':origin+pd.Timedelta(weeks=h),'method':method,'prediction':prediction,'actual':w.target.iloc[i]})
        f=pd.DataFrame(rows); dev=matched_forecasts(f[f.origin.between('2026-03-15','2026-06-28')],METHODS)
        for method,g in dev.groupby('method'): metrics_rows.append({'horizon':h,'split':'development','method':method,**metrics(g)})
        rank=dev[dev.method.ne('no-change')].assign(error=lambda x:(x.prediction-x.actual).abs()).groupby('method').error.mean(); chosen=rank.idxmin()
        for i,row in f.iterrows():
            prior=f[f.method.eq(row.method)&f.target_date.le(row.origin)&f.actual.notna()&f.prediction.notna()]; residual=(prior.actual-prior.prediction).abs().to_numpy()
            for level in [.8,.9]:
                suffix=int(level*100); q=np.sort(residual)[min(len(residual)-1,int(np.ceil((len(residual)+1)*level))-1)] if len(residual)>=10 else np.nan; f.loc[i,f'lower_{suffix}']=row.prediction-q; f.loc[i,f'upper_{suffix}']=row.prediction+q
        test=matched_forecasts(f[f.origin.ge('2026-08-30')],METHODS)
        for method,g in test.groupby('method'):
            row={'horizon':h,'split':'holdout','method':method,**metrics(g)}
            for level in [80,90]:
                valid=g[f'lower_{level}'].notna(); row[f'coverage_{level}']=g.loc[valid,'actual'].between(g.loc[valid,f'lower_{level}'],g.loc[valid,f'upper_{level}']).mean(); row[f'width_{level}']=(g[f'upper_{level}']-g[f'lower_{level}']).mean()
            metrics_rows.append(row)
        g=test[test.method.eq(chosen)].sort_values('origin'); benchmark=test[test.method.eq('no-change')]; g=g[g.origin.isin(benchmark.origin)]; benchmark=benchmark[benchmark.origin.isin(g.origin)]; skill=1-metrics(g)['mae_pp']/metrics(benchmark)['mae_pp']; ci=block_boot(g,h)
        phases=calendar_phase_metrics(g,h,g.origin.min()); supported=[r for r in phases if r['n']>=3]
        disjoint=max(r['n'] for r in phases); phase_gate=bool(supported and all(r['skill']>0 for r in supported))
        status='validated' if disjoint>=3 and skill>=.1 and ci[1]<0 and phase_gate else 'research_only'
        current=f[f.origin.eq(w.week_end.max())&f.method.eq(chosen)].iloc[0]; releases.append({'horizon':h,'chosen':chosen,'test_n':len(g),'disjoint_test_windows':disjoint,'phase_counts':[r['n'] for r in phases],'phase_gate':phase_gate,'skill':float(skill),'paired_ci_pp':ci,'status':status,'as_of':str(current.origin.date()),'target_date':str(current.target_date.date()),'exploratory_prediction_pct':float(current.prediction),'lower_80':float(current.lower_80),'upper_80':float(current.upper_80),'published_prediction_pct':float(current.prediction) if status=='validated' else None,'planning_flat_pct':0.})
        all_rows.append(f)
    pd.concat(all_rows).to_csv(out/'rolling_forecasts.csv',index=False); pd.DataFrame(metrics_rows).to_csv(out/'forecast_metrics.csv',index=False); (out/'summary.json').write_text(json.dumps(releases,indent=2)); print(json.dumps(releases,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--index',type=Path,required=True); p.add_argument('--out',type=Path,required=True); a=p.parse_args(); main(a.index,a.out)
