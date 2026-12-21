"""Local comparable asking-price reference, with explicit support and independent sellers."""
from dataclasses import dataclass
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

@dataclass(frozen=True)
class PeerSpec:
    name: str
    radius_km: float
    area_ratio: float
    balanced: bool

SPECS=(PeerSpec('local_1km',1,.20,False),PeerSpec('local_2km',2,.25,False),PeerSpec('balanced_2km',2,.25,True),PeerSpec('balanced_3km',3,.25,True))
ACTIVE_SPEC='balanced_2km'
MIN_PROFILES=10
MIN_GROUPS=3


def valid_reference(x):
    valid=x.observed_asking_price_per_m2.between(5000,100000)&x.area_m2.between(15,250)&x.longitude.between(20.7,21.4)&x.latitude.between(52,52.5)&x.developer_key.notna()&x.unit_key.notna()
    for flag in ['latest_price_conflict','price_consistency_conflict','location_conflict']:
        if flag in x: valid &= ~x[flag].fillna(True)
    if 'explicit_apartment' in x: valid &= x.explicit_apartment.fillna(False)
    if 'source_age_days' in x: valid &= x.source_age_days.le(7)
    if 'usable_coordinates' in x: valid &= x.usable_coordinates.fillna(False)
    return valid


def profiles(x):
    return pd.DataFrame({'group':x.developer_key.astype(str),'lon':x.longitude.round(5),'lat':x.latitude.round(5),'area':x.area_m2.round(2),'price':x.observed_asking_price_per_m2.round(2)},index=x.index)


def coordinate(x):
    # Local tangent-plane approximation is adequate for 1–3 km Warsaw radii.
    return np.column_stack(((x.longitude.to_numpy()-21)*111.32*np.cos(np.deg2rad(52.23)),(x.latitude.to_numpy()-52.23)*111.32))


def compare(frame,specs=SPECS):
    """Returns one frame per recipe, aligned to original rows. No own-seller comparator."""
    valid=valid_reference(frame); positions=np.flatnonzero(valid.to_numpy()); x=frame.iloc[positions].copy()
    reference=x.loc[~profiles(x).duplicated()].copy(); columns=['reference','n_profiles','n_groups','radius_km','median_distance_km','min_price','max_price']; output={s.name:np.full((len(frame),len(columns)),np.nan) for s in specs}
    if reference.empty: return {k:pd.DataFrame(v,index=frame.index,columns=columns) for k,v in output.items()}
    coords=coordinate(reference); tree=cKDTree(coords); query=coordinate(x); group_names,index=np.unique(reference.developer_key.astype(str),return_inverse=True); groups=index; group_map={name:i for i,name in enumerate(group_names)}; query_groups=x.developer_key.astype(str).map(group_map).fillna(-1).to_numpy(); price=reference.observed_asking_price_per_m2.to_numpy(); area=reference.area_m2.to_numpy()
    neighbours=tree.query_ball_point(query,max(s.radius_km for s in specs))
    for i,candidates in enumerate(neighbours):
        if not candidates: continue
        pos=positions[i]; candidates=np.asarray(candidates,dtype=int); distances=np.linalg.norm(coords[candidates]-query[i],axis=1); ratio=area[candidates]/x.area_m2.iloc[i]
        different=groups[candidates]!=query_groups[i]
        for spec in specs:
            keep=different & (distances<=spec.radius_km) & (ratio>=1/(1+spec.area_ratio)) & (ratio<=1+spec.area_ratio)
            ids=candidates[keep]; dist=distances[keep]; n=len(ids); unique=np.unique(groups[ids]); ng=len(unique)
            df=output[spec.name]; df[pos,1:4]=[n,ng,spec.radius_km]
            if n<MIN_PROFILES or ng<MIN_GROUPS: continue
            values=price[ids]
            if spec.balanced:
                order=np.lexsort((values,groups[ids])); ordered=values[order]; codes=groups[ids][order]
                starts=np.r_[0,np.flatnonzero(codes[1:]!=codes[:-1])+1]; ends=np.r_[starts[1:],len(codes)]; center_left=(starts+ends-1)//2; center_right=(starts+ends)//2
                ref=np.median((ordered[center_left]+ordered[center_right])/2)
            else: ref=np.median(values)
            df[pos]=[ref,n,ng,spec.radius_km,np.median(dist),values.min(),values.max()]
    return {k:pd.DataFrame(v,index=frame.index,columns=columns) for k,v in output.items()}


def active_reference(frame):
    return compare(frame,tuple(s for s in SPECS if s.name==ACTIVE_SPEC))[ACTIVE_SPEC]
