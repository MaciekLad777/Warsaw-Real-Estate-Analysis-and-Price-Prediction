"""Tie-neutral rank metrics and observability diagnostics for price-cut research."""
import numpy as np
import pandas as pd

PROBABILITY_BINS=[0,.01,.02,.05,.10,.20,.50,1.0]


def top_fraction(y, scores, fraction=.10):
    """Expected precision under random ordering of the boundary tie, plus sharp bounds."""
    y=np.asarray(y,dtype=int); scores=np.asarray(scores,dtype=float)
    if len(y)==0 or len(y)!=len(scores) or not np.isfinite(scores).all():
        raise ValueError('Nonempty finite scores and aligned labels required')
    if not 0<fraction<=1:
        raise ValueError('Fraction must be in (0,1]')
    k=max(1,int(np.ceil(len(y)*fraction)))
    threshold=np.partition(scores,len(scores)-k)[len(scores)-k]
    above=scores>threshold; tie=scores==threshold
    slots=k-int(above.sum()); events=int(y[tie].sum()); n_tie=int(tie.sum())
    base=int(y[above].sum()); expected=base+slots*events/n_tie
    low=base+max(0,slots-(n_tie-events)); high=base+min(slots,events)
    rate=float(y.mean()); positives=int(y.sum())
    return {'top_decile_precision':float(expected/k),'top_decile_precision_min':float(low/k),
            'top_decile_precision_max':float(high/k),'top_decile_lift':float(expected/k/rate) if rate else np.nan,
            'top_decile_recall':float(expected/positives) if positives else np.nan,
            'top_decile_n':k,'boundary_tie_n':n_tie,'boundary_tie_slots':slots}


def reliability_bins(labels,scores):
    """Fixed probability ranges; an equal score is never split by record order."""
    frame=pd.DataFrame({'label':np.asarray(labels),'score':np.asarray(scores)})
    frame['bin']=pd.cut(frame.score,PROBABILITY_BINS,include_lowest=True)
    return [{'bin':str(key),'n':len(g),'predicted':float(g.score.mean()),'observed':float(g.label.mean())}
            for key,g in frame.groupby('bin',observed=True)]


def observation_summary(frame):
    """Recorded cut endpoint and identification bounds under missing follow-up."""
    n=len(frame)
    if not n:
        return {'n':0,'recorded_events':0,'fully_observed':0,'unresolved':0,
                'recorded_rate':None,'upper_bound':None,'observable_rate':None}
    events=int(frame.label.eq(1).sum())
    full=frame.full_distinct_followup.astype(bool)
    resolved=full|frame.label.eq(1)
    unknown=int((~resolved).sum())
    return {'n':n,'recorded_events':events,'fully_observed':int(full.sum()),'unresolved':unknown,
            'recorded_rate':events/n,'upper_bound':(events+unknown)/n,
            'observable_rate':events/int(resolved.sum()) if resolved.any() else None}


def cohorts(frame):
    complete=frame.full_distinct_followup.fillna(False).astype(bool)
    return {'recorded_all':frame, 'four_distinct_weeks':frame[complete],
            'resolved_observed':frame[complete|frame.label.eq(1)]}
