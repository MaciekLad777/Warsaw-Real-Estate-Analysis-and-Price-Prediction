"""Verify the frozen opportunity release against the independent peer experiment."""
import argparse
from pathlib import Path
import pandas as pd
from .opportunity_screen import shortlist

def validate(previous, current, evidence, out):
    old=pd.read_parquet(previous).set_index('unit_key').sort_index()
    new=pd.read_parquet(current).set_index('unit_key').sort_index()
    assert old.index.equals(new.index)
    assert old.tier.equals(new.tier)
    assert old.eligible_priority.equals(new.eligible_priority)
    expected=pd.read_csv(evidence/'latest_signal_comparison.csv').set_index('method').loc['balanced_2km']
    supported=new.eligible_priority & new.peer_reference.notna()
    assert supported.sum()==expected.supported
    assert new.peer_signal.eq('concordant').sum()==expected.concordant
    assert new.peer_signal.eq('divergent').sum()==expected.divergent
    assert new.loc[supported,'peer_n_profiles'].ge(10).all()
    assert new.loc[supported,'peer_n_groups'].ge(3).all()
    assert new.loc[new.peer_signal.eq('concordant'),'point_gap'].ge(0).all()
    assert new.loc[new.peer_signal.eq('divergent'),'point_gap'].lt(0).all()
    assert new.loc[new.peer_signal.isin(['concordant','divergent']),'peer_gap'].ge(.10).all()
    cols=['district','street','area_m2','total_price_reference','observed_asking_price_per_m2','prediction','lower_80','peer_reference','peer_gap','point_gap','peer_n_profiles','peer_n_groups','peer_median_distance_km','peer_signal']
    # Preserve the unit key used as the deterministic ranking tie-breaker.
    new=new.reset_index()
    out.mkdir(parents=True,exist_ok=True)
    for name,kwargs in [('concordant_shortlist',dict(peer_comparison=True)),('divergent_context_sample',dict(peer_context=True))]:
        chosen=shortlist(new,**kwargs)
        assert chosen.peer_signal.eq('concordant' if kwargs.get('peer_comparison') else 'divergent').all()
        chosen[cols].to_csv(out/(name+'.csv'),index=False)
    print(f'Validated {len(new):,} production rows, {supported.sum():,} supported comparisons, and unchanged valuation tiers.')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['previous','current','evidence','out']:
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    validate(args.previous,args.current,args.evidence,args.out)
