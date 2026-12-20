"""Score current weekly developer offers with a frozen repricing research bundle."""
import argparse
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from .repricing_model import prepare_panel,calibrated


def main():
    p=argparse.ArgumentParser(); p.add_argument('--model',type=Path,required=True); p.add_argument('--offers',type=Path,required=True); p.add_argument('--index',type=Path,required=True); p.add_argument('--out',type=Path,required=True); p.add_argument('--as-of',required=True); a=p.parse_args()
    model=joblib.load(a.model); raw=pd.read_parquet(a.offers); raw=raw[pd.to_datetime(raw.week_end).le(pd.Timestamp(a.as_of))]; panel=prepare_panel(raw,pd.read_csv(a.index)); now=panel[panel.week_end.eq(panel.week_end.max())].copy()
    result=now[['unit_key','week_end','district','price_per_m2','area_m2','source_age_days','explicit_apartment','area_derived','observations_to_date']].copy()
    prediction=calibrated(model['calibration'],model['model'].predict(now)); result['research_probability']=prediction
    result['challenger_research_probability']=calibrated(model['challenger_calibration'],model['challenger'].predict(now)); result['developer_prior_research_probability']=model['developer_prior'].predict(now)
    result['publication_status']=model['status']; result['published_probability']=prediction if model['status']=='validated' else np.nan
    result['model_as_of']=model['as_of']; a.out.parent.mkdir(parents=True,exist_ok=True); result.to_parquet(a.out,index=False); print(result.publication_status.value_counts())

if __name__=='__main__': main()
