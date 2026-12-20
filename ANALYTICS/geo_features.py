"""Recreate the original project's geospatial distance logic on curated coordinates."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import least_squares
from scipy.spatial import cKDTree
from shapely.geometry import shape

EARTH_RADIUS_KM = 6371.0
LAYERS = {'train': 'Train_Warsaw.geojson', 'metro': 'Metro_Warsaw.geojson',
          'tram': 'Tram_Warsaw.geojson', 'bus': 'Bus_Warsaw.geojson', 'mall': 'Mall_Warsaw.geojson'}


def haversine_km(lat, lon, reference_lat, reference_lon):
    lat = np.radians(lat)
    lon = np.radians(lon)
    reference_lat = np.radians(reference_lat)
    reference_lon = np.radians(reference_lon)
    a = np.sin((reference_lat-lat)/2)**2 + np.cos(lat)*np.cos(reference_lat)*np.sin((reference_lon-lon)/2)**2
    return 2*EARTH_RADIUS_KM*np.arcsin(np.sqrt(np.clip(a,0,1)))


def unit_sphere(lat, lon):
    lat, lon = np.radians(lat), np.radians(lon)
    return np.column_stack((np.cos(lat)*np.cos(lon), np.cos(lat)*np.sin(lon), np.sin(lat)))


def fit_legacy_center(raw_dir):
    """Estimate the coordinate behind the historical source's center distance."""
    columns = ['city','latitude','longitude','centreDistance']
    samples = {}
    for year in (2023,2024):
        frames = [pd.read_csv(file,usecols=columns) for file in sorted(raw_dir.glob(f'apartments_pl_{year}_*.csv'))]
        if not frames:
            raise FileNotFoundError(f'Missing original listing files for {year}')
        raw = pd.concat(frames,ignore_index=True)
        city = raw[raw.city.eq('warszawa')].dropna(subset=columns[1:])
        city = city[city.latitude.between(52.0,52.5)&city.longitude.between(20.7,21.4)&city.centreDistance.between(0,40)]
        samples[year] = city.drop_duplicates(['latitude','longitude','centreDistance'])
    train, test = samples[2023], samples[2024]
    result = least_squares(lambda x: haversine_km(train.latitude.to_numpy(),train.longitude.to_numpy(),*x)-train.centreDistance,
        x0=[52.232,21.0067],bounds=([52.15,20.9],[52.30,21.1]),loss='soft_l1',f_scale=0.1)
    if not result.success:
        raise RuntimeError('Legacy center calibration did not converge')
    errors = abs(haversine_km(test.latitude.to_numpy(),test.longitude.to_numpy(),*result.x)-test.centreDistance.to_numpy())
    return {'latitude':float(result.x[0]),'longitude':float(result.x[1]),'fit_period':2023,'holdout_period':2024,
            'fit_distinct_coordinate_distance_rows':len(train),'holdout_distinct_coordinate_distance_rows':len(test),
            'holdout_mae_km':float(errors.mean()),'holdout_median_absolute_error_km':float(np.median(errors)),
            'holdout_p95_absolute_error_km':float(np.quantile(errors,.95))}


def distance_features(coordinates, raw_dir):
    center = fit_legacy_center(raw_dir)
    result = coordinates[['longitude','latitude']].copy()
    result['centre_distance_km'] = haversine_km(result.latitude.to_numpy(),result.longitude.to_numpy(),center['latitude'],center['longitude'])
    points = unit_sphere(result.latitude.to_numpy(),result.longitude.to_numpy())
    sources = {}
    for name,file_name in LAYERS.items():
        raw = (raw_dir/file_name).read_bytes()
        locations = []
        for feature in json.loads(raw.decode('utf-8'))['features']:
            geom = shape(feature['geometry'])
            point = geom if geom.geom_type=='Point' else geom.centroid
            if not point.is_empty:
                locations.append((point.y,point.x))
        coords = np.array(locations,dtype=float)
        chord,_ = cKDTree(unit_sphere(coords[:,0],coords[:,1])).query(points,k=1)
        result[f'{name}_distance_km'] = 2*EARTH_RADIUS_KM*np.arcsin(np.clip(chord/2,0,1))
        sources[name] = {'file':file_name,'locations':len(locations),'sha256':hashlib.sha256(raw).hexdigest(),
                         'geometry':'point or source polygon centroid' if name=='mall' else 'point'}
    return result, {'center':center,'infrastructure_layers':sources,'distance_unit':'km','method':'nearest great-circle distance; spherical chord search',
                    'vintage':'Original repository infrastructure snapshots; exact observation date undocumented.'}
