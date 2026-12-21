"""Run the frozen weekly opportunity screen and filter a buyer shortlist."""
import argparse
from pathlib import Path
import joblib
import pandas as pd
from .opportunity_research import screen_week
from .opportunity_screen import shortlist


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--data',type=Path,required=True); p.add_argument('--model',type=Path,required=True); p.add_argument('--out',type=Path,required=True); p.add_argument('--as-of',required=True); p.add_argument('--district'); p.add_argument('--max-price',type=float); p.add_argument('--min-area',type=float); p.add_argument('--max-area',type=float); p.add_argument('--limit',type=int,default=20); p.add_argument('--no-diversify',action='store_true'); modes=p.add_mutually_exclusive_group(); modes.add_argument('--watchlist',action='store_true'); modes.add_argument('--peer-comparison',action='store_true'); modes.add_argument('--peer-context',action='store_true'); a=p.parse_args()
    if a.limit<1: p.error('--limit must be positive')
    if a.min_area is not None and a.max_area is not None and a.min_area>a.max_area: p.error('minimum area exceeds maximum area')
    offers=pd.read_parquet(a.data/'weekly_offers.parquet'); features=pd.read_parquet(a.data/'valuation_scoring.parquet'); bundle=joblib.load(a.model); week=pd.Timestamp(a.as_of)
    if week not in set(pd.to_datetime(features.valuation_date)): p.error('No prepared valuation observations at requested week')
    if week<pd.Timestamp(bundle['as_of']): p.error('Use a model fitted as of the requested historical week')
    results=screen_week(bundle,offers,features,week); chosen=shortlist(results,limit=a.limit,district=a.district,max_price=a.max_price,min_area=a.min_area,max_area=a.max_area,diversify=not a.no_diversify,watchlist=a.watchlist,peer_comparison=a.peer_comparison,peer_context=a.peer_context)
    a.out.mkdir(parents=True,exist_ok=True); results.to_parquet(a.out/'all_opportunities.parquet',index=False); chosen.to_csv(a.out/('peer_context.csv' if a.peer_context else 'peer_comparison.csv' if a.peer_comparison else 'watchlist.csv' if a.watchlist else 'shortlist.csv'),index=False)
    print(results.tier.value_counts().to_string()); print(f'{len(chosen)} inspection candidates match the requested filters')

if __name__=='__main__': main()


