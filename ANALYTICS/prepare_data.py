"""Build reproducible transaction, weekly offer and shared valuation datasets."""
import argparse
import hashlib
import json
import os
import subprocess
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow.parquet as pq

from ANALYTICS.geo_features import distance_features
from live_data.audit_market import one, records, setup_market_views, sql_path

ROOT = Path(__file__).resolve().parents[1]
GEO_FEATURES = ['centre_distance_km','train_distance_km','metro_distance_km','tram_distance_km','bus_distance_km','mall_distance_km']
CORE_FEATURES = ['valuation_date','market','area_m2','district','longitude','latitude',*GEO_FEATURES]


def git_revision(path):
    return subprocess.check_output(['git','-C',str(path),'rev-parse','HEAD'],text=True).strip()


def write_parquet(db, out, file_name, query):
    path = out/file_name
    print(f'Writing {file_name}',flush=True)
    db.execute(f"COPY ({query}) TO {sql_path(path)} (FORMAT PARQUET, COMPRESSION ZSTD)")
    with path.open('rb') as file:
        digest = hashlib.file_digest(file,'sha256').hexdigest()
    return {'file':file_name,'rows':pq.ParquetFile(path).metadata.num_rows,
            'bytes':path.stat().st_size,'sha256':digest}


def build(data, out, as_of):
    out.mkdir(parents=True,exist_ok=True)
    db = duckdb.connect()
    db.execute("SET memory_limit=?", [os.environ.get('WEEKLY_DUCKDB_MEMORY','2GB')])
    db.execute("SET threads=4")
    db.execute(f"SET temp_directory={sql_path(out/'.duckdb-temp')}")
    db.execute("CREATE TEMP TABLE config(as_of DATE)")
    db.execute("INSERT INTO config VALUES (?)",[as_of])
    code_revision = git_revision(ROOT)
    code_hashes = {str(path.relative_to(ROOT)).replace('\\','/'): hashlib.sha256(path.read_bytes()).hexdigest() for path in (ROOT/'ANALYTICS/prepare_data.py', ROOT/'ANALYTICS/prepare_data.sql', ROOT/'ANALYTICS/geo_features.py', ROOT/'live_data/audit_market.py')}
    setup_market_views(db,data)
    db.execute(f"CREATE TEMP VIEW wfs AS SELECT * FROM read_parquet({sql_path(data/'rcn/wfs/changes.parquet')})")
    db.execute((ROOT/'ANALYTICS/prepare_data.sql').read_text(encoding='utf-8-sig'))
    # Free the wide raw staging relations after the compact curated outputs exist.
    for table in ('transaction_reconciled','wfs_unique','resource_provenance','week_documents','week_candidate_rows','unit_candidates','unit_conflicts','snapshots','content_stats','price','street_district','address_district'):
        db.execute(f'DROP TABLE {table}')
    print('Reconciled RCN and weekly snapshots; released intermediate relations',flush=True)

    coordinates = db.execute("""
      SELECT DISTINCT longitude,latitude FROM prepared_transactions WHERE usable_coordinates
      UNION SELECT DISTINCT longitude,latitude FROM prepared_weekly_offers WHERE usable_coordinates
    """).df()
    geo,geo_metadata = distance_features(coordinates,ROOT/'RAW_DATA')
    db.register('geo_frame',geo)
    db.execute('CREATE TEMP TABLE geo_features AS SELECT * FROM geo_frame')
    db.unregister('geo_frame')
    print(f'Calculated spatial features for {len(geo):,} distinct coordinates',flush=True)
    geo_columns = ', '.join('g.'+name for name in GEO_FEATURES)
    db.execute(f"""
      CREATE TEMP VIEW transactions_enriched AS
      SELECT t.*, {geo_columns} FROM prepared_transactions t
      LEFT JOIN geo_features g ON t.usable_coordinates AND t.longitude=g.longitude AND t.latitude=g.latitude;
      CREATE TEMP VIEW weekly_offers_enriched AS
      SELECT t.*, {geo_columns} FROM prepared_weekly_offers t
      LEFT JOIN geo_features g ON t.usable_coordinates AND t.longitude=g.longitude AND t.latitude=g.latitude;
    """)
    metrics = {
        'source_catalog':one(db,"""SELECT (SELECT count(*) FROM catalog) AS resources,(SELECT count(*) FROM ledger) AS processed_resources,
          (SELECT count(*) FROM ledger WHERE status='parsed' AND warsaw_rows>0) AS warsaw_resources,
          (SELECT count(DISTINCT dataset_id) FROM ledger WHERE status='parsed' AND warsaw_rows>0) AS warsaw_datasets"""),
        'transaction_reconciliation':one(db,"""SELECT count(*) AS records,
          count(DISTINCT transaction_key) AS distinct_keys,count(*) FILTER(source_kind='archive') AS archive_only,
          count(*) FILTER(source_kind='archive_with_wfs_revision') AS matched_wfs,count(*) FILTER(source_kind='wfs_addition') AS wfs_additions,
          count(*) FILTER(wfs_price_changed) AS wfs_price_revisions,count(*) FILTER(basic_eligible) AS basic_eligible,
          count(*) FILTER(broad_eligible) AS broad_eligible,count(*) FILTER(strict_eligible) AS strict_eligible,
          count(*) FILTER(strict_eligible AND district IS NOT NULL) AS strict_with_district,
          count(*) FILTER(strict_eligible AND metro_distance_km IS NOT NULL) AS strict_with_spatial_features,
          count(*) FILTER(strict_eligible AND rooms IS NOT NULL) AS strict_with_rooms,
          count(*) FILTER(strict_eligible AND floor IS NOT NULL) AS strict_with_floor,
          count(*) FILTER(source_kind='wfs_addition' AND strict_eligible) AS strict_wfs_additions,
          min(deed_date) FILTER(valid_deed_date) AS first_valid_deed,max(deed_date) FILTER(valid_deed_date) AS last_valid_deed
          FROM transactions_enriched"""),
        'transaction_exclusions':records(db,"SELECT eligibility_reason,count(*) AS records FROM prepared_transactions GROUP BY 1 ORDER BY records DESC"),
        'transaction_by_market':records(db,"SELECT market,count(*) AS records,count(*) FILTER(strict_eligible) AS strict_candidates,count(*) FILTER(broad_eligible) AS broad_candidates FROM prepared_transactions GROUP BY 1 ORDER BY records DESC"),
        'weekly_panel':one(db,"""SELECT count(*) AS observations,count(DISTINCT unit_key) AS distinct_unit_keys,count(DISTINCT week_end) AS represented_weeks,
          count(*)-count(DISTINCT concat_ws('|',week_end,unit_key)) AS duplicate_unit_weeks,
          count(*) FILTER(source_age_days<0 OR source_age_days>13) AS invalid_source_age,
          count(*) FILTER(effective_date>snapshot_date) AS invalid_effective_dates,
          count(*) FILTER(snapshot_date>week_end) AS future_snapshots,
          count(*) FILTER(latest_price_conflict) AS flagged_price_conflicts,
          count(*) FILTER(identity_quality='developer_address_unit') AS developer_address_unit_rows,
          min(week_end) AS first_week,max(week_end) AS last_week FROM weekly_offers_enriched"""),
        'last_week':one(db,"SELECT * FROM weekly_coverage ORDER BY week_end DESC LIMIT 1"),
        'latest_week_details':one(db,"""SELECT count(*) AS identifiable_candidates,
          count(*) FILTER(metro_distance_km IS NOT NULL) AS with_spatial_features,
          count(*) FILTER(explicit_apartment) AS explicitly_residential,
          count(*) FILTER(area_derived) AS area_derived,
          count(*) FILTER(rooms IS NOT NULL) AS rooms_present,
          count(*) FILTER(floor IS NOT NULL) AS floor_present,
          count(*) FILTER(reported_status_present) AS availability_status_present,
          count(*) FILTER(district IS NOT NULL) AS district_present,count(DISTINCT district) AS districts_represented,
          count(*) FILTER(latest_price_conflict) AS flagged_price_conflicts
          FROM weekly_offers_enriched WHERE week_end=(SELECT max(week_end) FROM report_weeks)"""),
    }
    tx=metrics['transaction_reconciliation']; panel=metrics['weekly_panel']
    assert tx['records']==tx['distinct_keys'], 'Transaction identity is not unique.'
    assert panel['duplicate_unit_weeks']==0, 'Duplicate unit-week keys.'
    assert panel['invalid_source_age']==panel['invalid_effective_dates']==panel['future_snapshots']==0, 'As-of dates or source age are inconsistent.'
    assert tx['strict_eligible']>0 and metrics['last_week']['identifiable_candidates']>0, 'Empty valuation population.'
    assert db.execute('SELECT count(*) FROM transactions_enriched').fetchone()[0]==db.execute('SELECT count(*) FROM prepared_transactions').fetchone()[0], 'Geographic join expanded transactions.'
    assert db.execute('SELECT count(*) FROM weekly_offers_enriched').fetchone()[0]==db.execute('SELECT count(*) FROM prepared_weekly_offers').fetchone()[0], 'Geographic join expanded weekly offers.'
    print('Validated grain, time boundaries and geographic join cardinality',flush=True)
    # Model input columns are shared between the two markets. Listing price and labels
    # stay outside the input whitelist, as do IDs, future records and source metadata.
    shared = ', '.join(['market','area_m2','district',
                       'CASE WHEN usable_coordinates THEN longitude END AS longitude',
                       'CASE WHEN usable_coordinates THEN latitude END AS latitude',*GEO_FEATURES])
    files = [write_parquet(db,out,'transactions.parquet','SELECT * FROM transactions_enriched ORDER BY deed_date,transaction_key'),
             write_parquet(db,out,'weekly_offers.parquet','SELECT * FROM weekly_offers_enriched ORDER BY week_end,unit_key'),
             write_parquet(db,out,'weekly_coverage.parquet','SELECT * FROM weekly_coverage ORDER BY week_end'),
             write_parquet(db,out,'valuation_training.parquet',f'SELECT transaction_key,deed_date AS valuation_date,{shared},target_price_per_m2 FROM transactions_enriched WHERE strict_eligible ORDER BY deed_date,transaction_key'),
             write_parquet(db,out,'valuation_scoring.parquet',f"SELECT unit_key,week_end AS valuation_date,'primary' AS market,area_m2,district,CASE WHEN usable_coordinates THEN longitude END AS longitude,CASE WHEN usable_coordinates THEN latitude END AS latitude,{', '.join(GEO_FEATURES)},price_pln AS observed_asking_price_pln,price_per_m2 AS observed_asking_price_per_m2,area_derived,explicit_apartment,source_age_days,latest_price_conflict FROM weekly_offers_enriched ORDER BY week_end,unit_key")]
    contract = {'core_model_features':CORE_FEATURES,'label':'target_price_per_m2','training_key':'transaction_key','scoring_key':['unit_key','valuation_date'],
        'date_feature_policy':'Derive calendar variables from valuation_date; training/evaluation splits must use time and geography.',
        'forbidden_features':['target_price_per_m2','price_pln','price_per_m2','SquareMeterPrice','observed_asking_price_pln','observed_asking_price_per_m2','transaction_key','unit_key','registry_version','source_age_days','latest_price_conflict','area_derived','explicit_apartment'],
        'optional_rich_features':['rooms','floor','buildYear','buildingMaterial','condition','schoolDistance','clinicDistance','kindergartenDistance','restaurantDistance','collegeDistance','pharmacyDistance'],
        'notes':['Only whitelist columns may reach the model. Geography is missing where GPS is missing or conflicts with the address.','Legacy and current infrastructure dates are incompletely documented; use vintage sensitivity checks.','RCN archive registration history is unavailable; historical valuation evaluation needs conservative reporting-lag scenarios, not simulated exact publication dates.','Area may be inferred from both advertised price fields in the scoring population; preserve the flag for uncertainty and assess sensitivity.']}
    manifest={'data_revision':git_revision(data),'code_revision':code_revision,'code_hashes':code_hashes,'as_of':as_of.isoformat(),
        'week_definition':'Monday-Sunday; report_week_end is Sunday; 14-day source lookback.',
        'source_availability':'Resource metadata date is not a guaranteed retrieval/publication timestamp. Ledger retrieval batch and RCN version are stored separately.',
        'transaction_reconciliation':'WFS fields override archival fields only when available; original archival price and source version are retained for overlapping records.',
        'geo':geo_metadata,'legacy_preprocessed_rows':len(pd.read_csv(ROOT/'PREPROCESSED_DATA/Preprocesed_data.csv',usecols=['SquareMeterPrice'])),
        'legacy_raw_files':len(list((ROOT/'RAW_DATA').glob('apartments_pl_*.csv'))),
        'validation':metrics,'files':files}
    (out/'feature_contract.json').write_text(json.dumps(contract,indent=2,ensure_ascii=False),encoding='utf-8')
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False,default=str),encoding='utf-8')
    db.close()
    print(json.dumps(metrics,indent=2,default=str),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',required=True,type=Path,help='Local checkout of the market-data branch')
    parser.add_argument('--out',required=True,type=Path,help='Generated model data directory')
    parser.add_argument('--as-of',required=True,type=date.fromisoformat,help='Explicit data observation cutoff YYYY-MM-DD')
    args=parser.parse_args()
    build(args.data.resolve(),args.out.resolve(),args.as_of)


if __name__=='__main__':
    main()
