"""Reproducible coverage and quality audit of the Warsaw market data branch.

The observed file/date and unit populations are kept distinct. A price-list
observation is not a sale or a guaranteed available listing.
"""
import argparse
import json
from datetime import date
from pathlib import Path

import duckdb


def sql_path(path):
    return "'" + path.as_posix().replace("'", "''") + "'"


def records(db, query):
    cursor = db.execute(query)
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def one(db, query):
    return records(db, query)[0]


def export(db, out, name, query):
    db.execute(f"COPY ({query}) TO {sql_path(out / (name + '.csv'))} (HEADER, DELIMITER ',')")


def setup_market_views(db, data):
    """Create the shared audited source, offer and transaction relations."""
    db.execute(f"CREATE TEMP VIEW catalog AS SELECT * FROM read_parquet({sql_path(data/'asking/catalog.parquet')})")
    db.execute(f"CREATE TEMP VIEW attempts AS SELECT * FROM read_parquet({sql_path(data/'asking/resources/*.parquet')}, union_by_name=true, filename=true)")
    db.execute("""
        CREATE TEMP TABLE ledger AS SELECT * EXCLUDE(filename) FROM attempts
        QUALIFY row_number() OVER (PARTITION BY resource_id ORDER BY attempt DESC, filename DESC) = 1
    """)
    db.execute(f"CREATE TEMP VIEW raw_price AS SELECT * FROM read_parquet({sql_path(data/'asking/content/*.parquet')}, union_by_name=true)")
    db.execute(f"CREATE TEMP VIEW rcn_archive AS SELECT * FROM read_parquet({sql_path(data/'rcn/*.parquet')}, union_by_name=true)")
    db.execute("""
        CREATE MACRO canonical(value) AS trim(regexp_replace(strip_accents(lower(replace(replace(coalesce(cast(value AS VARCHAR), ''), 'Ł', 'L'), 'ł', 'l'))), '\\s+', ' ', 'g'));
        CREATE MACRO street_key(value) AS trim(regexp_replace(canonical(value), '^(ulica|ul\\.|aleja|al\\.)\\s+', ''));
        CREATE MACRO building_key(value) AS regexp_replace(canonical(value), '^([0-9]+)\\.0$', '\\1');
        CREATE TEMP TABLE address_district AS
          SELECT street_key(street) AS st, building_key(building) AS bn, min(district) AS resolved
          FROM rcn_archive WHERE district IS NOT NULL AND street_key(street)<>'' AND building_key(building)<>''
          GROUP BY 1,2 HAVING count(DISTINCT district)=1;
        CREATE TEMP TABLE street_district AS
          SELECT st, min(resolved) AS resolved FROM address_district GROUP BY st
          HAVING count(DISTINCT resolved)=1 AND count(*)>=3;
        CREATE TEMP TABLE price AS
          WITH normalized AS (
            SELECT *, street_key(street) AS st, building_key(building) AS bn,
              canonical(investment) AS project, canonical(unit_id) AS unit,
              canonical(property_type) AS property, canonical(status) AS offer_status,
              coalesce(try_cast(valid_from AS DATE), try_cast(try_strptime(valid_from, ['%d.%m.%Y','%d-%m-%Y','%d/%m/%Y','%Y/%m/%d']) AS DATE)) AS effective_date
            FROM raw_price
          ), classified AS (
            SELECT n.*, coalesce(a.resolved, s.resolved, n.district) AS resolved_district,
              CASE WHEN a.resolved IS NOT NULL THEN 'RCN exact address' WHEN s.resolved IS NOT NULL THEN 'RCN single district street'
                   WHEN n.district IS NOT NULL THEN 'reported coordinates' ELSE 'unknown' END AS district_source,
              coalesce(a.resolved,s.resolved) IS NOT NULL AND n.district IS NOT NULL AND coalesce(a.resolved,s.resolved)<>n.district AS location_conflict,
              regexp_matches(property, 'lokal mieszkaln|mieszkanie|apartment|flat') AS explicit_apartment,
              regexp_matches(offer_status, 'sprzedan|sold|rezerw|reserv|niedostep') AS explicitly_unavailable,
              CASE WHEN unit<>'' THEN sha256(coalesce(nullif(developer_key,''),'dataset:'||dataset_id)||'|'||
                CASE WHEN st<>'' AND bn<>'' THEN st||'|'||bn ELSE st||'|'||project||'|dataset:'||dataset_id END||'|'||unit) END AS unit_key
            FROM normalized n LEFT JOIN address_district a USING(st,bn) LEFT JOIN street_district s USING(st)
          )
          SELECT *, coalesce(price_per_m2 BETWEEN 2000 AND 100000 AND area_m2 BETWEEN 10 AND 500 AND
            (property='' OR explicit_apartment), false) AS plausible,
            CASE WHEN price_pln>0 AND area_m2>0 AND price_per_m2>0 AND NOT coalesce(area_derived,false)
              THEN abs(price_pln - price_per_m2*area_m2)/price_pln END AS relative_price_difference
          FROM classified;
        CREATE TEMP TABLE content_stats AS
          SELECT dataset_id, source_sha256, count(*) AS stored_rows, count(*) FILTER(plausible) AS plausible_rows,
            count(*) FILTER(plausible AND explicit_apartment) AS explicitly_apartment_rows,
            count(*) FILTER(plausible AND unit_key IS NOT NULL) AS identified_rows,
            count(*) FILTER(plausible AND resolved_district IS NOT NULL) AS located_rows,
            count(*) FILTER(plausible AND area_derived) AS derived_area_rows,
            count(*) FILTER(plausible AND offer_status<>'') AS status_rows,
            count(*) FILTER(plausible AND effective_date IS NOT NULL) AS effective_date_rows,
            count(*) FILTER(plausible AND relative_price_difference IS NOT NULL) AS price_check_rows,
            count(*) FILTER(plausible AND relative_price_difference>0.02) AS price_conflict_rows
          FROM price GROUP BY 1,2;
        CREATE TEMP TABLE snapshots AS
          SELECT DISTINCT l.dataset_id, try_cast(l.date AS DATE) AS snapshot_date, l.sha256
          FROM ledger l JOIN content_stats p ON l.dataset_id=p.dataset_id AND l.sha256=p.source_sha256
          WHERE l.status='parsed' AND l.warsaw_rows>0 AND try_cast(l.date AS DATE) IS NOT NULL;
    """)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--as-of', default=date.today().isoformat())
    args = parser.parse_args()
    data, out = args.data.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    db = duckdb.connect()
    db.execute("SET memory_limit='4GB'")
    db.execute("SET threads=4")
    db.execute(f"SET temp_directory={sql_path(out / '.duckdb-temp')}")
    as_of = date.fromisoformat(args.as_of).isoformat()
    setup_market_views(db, data)
    summary = {'as_of':as_of}
    summary['ingestion'] = one(db,"""
      SELECT (SELECT count(*) FROM catalog) AS catalog_resources,
        (SELECT count(*) FROM ledger) AS attempted_resources,
        (SELECT count(*) FROM attempts) AS total_attempts,
        (SELECT count(*) FROM catalog c LEFT JOIN ledger l USING(resource_id) WHERE l.resource_id IS NULL) AS unattempted,
        (SELECT count(*) FROM ledger WHERE status='parsed') AS parsed,
        (SELECT count(*) FROM ledger WHERE status='parsed' AND warsaw_rows>0) AS warsaw_resources,
        (SELECT count(DISTINCT dataset_id) FROM ledger WHERE status='parsed' AND warsaw_rows>0) AS warsaw_datasets,
        (SELECT count(*) FROM ledger WHERE status='parsed' AND warsaw_rows=0) AS parsed_without_warsaw,
        (SELECT count(*) FROM ledger WHERE status='failed') AS failed,
        (SELECT count(*) FROM ledger WHERE status='error') AS parse_error,
        (SELECT count(*) FROM ledger WHERE status='unsupported') AS unsupported,
        (SELECT count(*) FROM ledger WHERE status IN ('failed','error') AND attempt<3) AS retryable,
        (SELECT count(*) FROM ledger l LEFT JOIN content_stats p ON l.dataset_id=p.dataset_id AND l.sha256=p.source_sha256
          WHERE warsaw_rows>0 AND l.status='parsed' AND p.dataset_id IS NULL) AS missing_price_content,
        (SELECT count(*) FROM content_stats p LEFT JOIN ledger l ON l.dataset_id=p.dataset_id AND l.sha256=p.source_sha256
          WHERE l.dataset_id IS NULL) AS orphan_price_content
    """)
    summary['confirmed_source_coverage'] = one(db,"""
      WITH confirmed AS (SELECT DISTINCT dataset_id FROM ledger WHERE warsaw_rows>0 AND status='parsed')
      SELECT count(*) AS indexed_resources, count(l.resource_id) AS attempted_resources,
        count(*) FILTER(l.status='parsed') AS parsed_resources,
        count(*) FILTER(l.status='parsed' AND l.warsaw_rows>0) AS warsaw_resources,
        count(*) FILTER(l.status IN ('failed','error','unsupported')) AS terminal_or_failed,
        count(DISTINCT c.dataset_id) AS datasets
      FROM catalog c JOIN confirmed s USING(dataset_id) LEFT JOIN ledger l USING(resource_id)
    """)
    summary['price_content'] = one(db,"""
      SELECT count(*) AS stored_price_rows, count(DISTINCT dataset_id||'|'||source_sha256) AS unique_source_documents,
        count(*) FILTER(plausible) AS plausible_price_area_rows,
        count(*) FILTER(plausible AND explicit_apartment) AS plausible_explicit_apartments,
        count(*) FILTER(plausible AND property='') AS plausible_unknown_property_type,
        count(*) FILTER(NOT plausible) AS rejected_by_plausibility,
        count(*) FILTER(price_per_m2 IS NULL) AS missing_price_per_m2,
        count(*) FILTER(price_pln IS NULL) AS missing_total_price,
        count(*) FILTER(area_m2 IS NULL) AS missing_area,
        count(*) FILTER(area_derived) AS derived_area,
        count(*) FILTER(price_per_m2<=0 OR price_pln<=0 OR area_m2<=0) AS nonpositive_values,
        count(*) FILTER(relative_price_difference IS NOT NULL) AS cross_price_checks,
        count(*) FILTER(relative_price_difference>0.02) AS price_disagreement_over_2pct,
        count(*) FILTER(plausible AND unit_key IS NOT NULL) AS plausible_with_unit_key,
        count(DISTINCT unit_key) FILTER(plausible) AS distinct_identifiable_units_all_history,
        count(DISTINCT developer_key) FILTER(plausible) AS distinct_developer_keys,
        count(*) FILTER(plausible AND developer_key IS NULL) AS plausible_missing_developer_key,
        count(*) FILTER(plausible AND effective_date IS NOT NULL) AS plausible_with_effective_date,
        count(*) FILTER(plausible AND offer_status<>'') AS plausible_with_status,
        count(*) FILTER(plausible AND resolved_district IS NOT NULL) AS plausible_with_district,
        count(*) FILTER(plausible AND rooms IS NOT NULL) AS plausible_with_rooms,
        count(*) FILTER(plausible AND floor IS NOT NULL) AS plausible_with_floor,
        count(*) FILTER(location_conflict AND plausible) AS coordinate_address_conflicts,
        quantile_cont(price_per_m2,[0.01,0.5,0.99]) FILTER(plausible) AS plausible_price_m2_quantiles
      FROM price
    """)
    summary['snapshot_integrity'] = one(db,f"""
      SELECT count(*) AS distinct_dataset_date_content_snapshots,
        count(DISTINCT snapshot_date) FILTER(snapshot_date<=DATE '{as_of}') AS observed_days,
        min(snapshot_date) AS first_source_date,
        max(snapshot_date) FILTER(snapshot_date<=DATE '{as_of}') AS latest_source_date,
        count(*) FILTER(snapshot_date>DATE '{as_of}') AS future_dated_snapshots,
        sum(p.stored_rows) FILTER(snapshot_date<=DATE '{as_of}') AS reconstructed_observations,
        sum(p.plausible_rows) FILTER(snapshot_date<=DATE '{as_of}') AS reconstructed_plausible_observations,
        sum(p.identified_rows) FILTER(snapshot_date<=DATE '{as_of}') AS reconstructed_identified_observations
      FROM snapshots s JOIN content_stats p ON s.dataset_id=p.dataset_id AND s.sha256=p.source_sha256
    """)
    summary['effective_date_quality'] = one(db,f"""
      SELECT count(*) FILTER(p.plausible) AS plausible_observations,
        count(*) FILTER(p.plausible AND effective_date IS NOT NULL) AS effective_dates_present,
        count(*) FILTER(p.plausible AND effective_date>snapshot_date) AS declared_price_date_after_snapshot,
        count(*) FILTER(p.plausible AND effective_date<DATE '2000-01-01') AS implausibly_old_price_dates
      FROM snapshots s JOIN price p ON s.dataset_id=p.dataset_id AND s.sha256=p.source_sha256
      WHERE snapshot_date<=DATE '{as_of}'
    """)
    summary['source_url_risk'] = one(db,"""
      WITH external AS (SELECT c.dataset_id,c.resource_id,c.url,c.date,l.sha256 FROM catalog c JOIN ledger l USING(resource_id)
        WHERE l.warsaw_rows>0 AND l.status='parsed' AND NOT regexp_matches(coalesce(c.url,''),'^https?://api\\.dane\\.gov\\.pl/')),
      recurring AS (SELECT dataset_id,url,count(DISTINCT date) AS dates,count(DISTINCT sha256) AS hashes FROM external GROUP BY 1,2 HAVING count(DISTINCT date)>1)
      SELECT (SELECT count(*) FROM external) AS external_warsaw_resources,
        (SELECT count(*) FROM recurring) AS repeated_external_url_groups,
        (SELECT count(*) FROM recurring WHERE hashes=1) AS repeated_external_single_hash_groups,
        (SELECT coalesce(sum(dates),0) FROM recurring WHERE hashes=1) AS date_url_pairs_at_mutability_risk
    """)
    daily_query = f"""
      SELECT snapshot_date, count(DISTINCT s.dataset_id) AS datasets, count(*) AS distinct_snapshots,
        sum(stored_rows) AS price_observations, sum(plausible_rows) AS plausible_observations,
        sum(identified_rows) AS identified_observations, sum(located_rows) AS district_observations
      FROM snapshots s JOIN content_stats p ON s.dataset_id=p.dataset_id AND s.sha256=p.source_sha256
      WHERE snapshot_date<=DATE '{as_of}' GROUP BY 1 ORDER BY 1
    """
    export(db,out,'daily_coverage',daily_query)
    summary['calendar'] = one(db,f"""
      WITH history AS ({daily_query}) SELECT count(*) AS days_with_warsaw_data,
        date_diff('day',min(snapshot_date),max(snapshot_date))+1 AS calendar_days,
        count(*) FILTER(datasets>=50) AS days_with_at_least_50_sources,
        count(*) FILTER(datasets>=100) AS days_with_at_least_100_sources,
        median(datasets) AS median_sources_per_observed_day, max(datasets) AS maximum_sources_on_one_day
      FROM history
    """)
    export(db,out,'monthly_coverage',f"""
      SELECT date_trunc('month',snapshot_date) AS month, count(DISTINCT s.dataset_id) AS datasets,
         count(DISTINCT snapshot_date) AS observed_days, count(*) AS distinct_snapshots,
         sum(stored_rows) AS price_observations,sum(plausible_rows) AS plausible_observations,
         sum(derived_area_rows) AS derived_area_observations,sum(status_rows) AS status_observations,
         sum(effective_date_rows) AS effective_date_observations,sum(identified_rows) AS identified_observations,
         sum(located_rows) AS district_observations,sum(price_check_rows) AS independently_checkable_observations,
         sum(price_conflict_rows) AS price_conflict_observations
      FROM snapshots s JOIN content_stats p ON s.dataset_id=p.dataset_id AND s.sha256=p.source_sha256
      WHERE snapshot_date<=DATE '{as_of}' GROUP BY 1 ORDER BY 1
    """)
    export(db,out,'source_coverage',f"""
      SELECT c.dataset_id, count(*) AS indexed_resources, count(l.resource_id) AS attempted_resources,
        count(*) FILTER(l.status='parsed') AS parsed_resources, count(*) FILTER(l.warsaw_rows>0 AND l.status='parsed') AS warsaw_resources,
        count(DISTINCT try_cast(c.date AS DATE)) FILTER(try_cast(c.date AS DATE)<=DATE '{as_of}') AS catalog_days,
        count(DISTINCT try_cast(l.date AS DATE)) FILTER(l.warsaw_rows>0 AND l.status='parsed' AND try_cast(l.date AS DATE)<=DATE '{as_of}') AS warsaw_days,
        min(try_cast(l.date AS DATE)) FILTER(l.warsaw_rows>0 AND l.status='parsed') AS first_warsaw_date,
        max(try_cast(l.date AS DATE)) FILTER(l.warsaw_rows>0 AND l.status='parsed' AND try_cast(l.date AS DATE)<=DATE '{as_of}') AS last_warsaw_date,
        count(*) FILTER(l.status IN ('failed','error','unsupported')) AS unresolved_resources
      FROM catalog c LEFT JOIN ledger l USING(resource_id) GROUP BY c.dataset_id ORDER BY warsaw_resources DESC
    """)
    summary['current_windows'] = {}
    for reference in (as_of, '2026-09-30', '2026-12-13'):
        day = date.fromisoformat(reference).isoformat()
        if day > as_of:
            continue
        db.execute(f"""
          CREATE OR REPLACE TEMP TABLE recent_keys AS SELECT * FROM snapshots
            WHERE snapshot_date BETWEEN DATE '{day}'-INTERVAL '13 days' AND DATE '{day}'
            QUALIFY snapshot_date=max(snapshot_date) OVER (PARTITION BY dataset_id);
          CREATE OR REPLACE TEMP TABLE recent AS SELECT p.*,s.snapshot_date FROM recent_keys s
            JOIN price p ON s.dataset_id=p.dataset_id AND s.sha256=p.source_sha256
            WHERE plausible AND NOT explicitly_unavailable;
          CREATE OR REPLACE TEMP TABLE current_units AS SELECT * FROM recent WHERE unit_key IS NOT NULL
            QUALIFY row_number() OVER (PARTITION BY unit_key ORDER BY CASE WHEN effective_date<=snapshot_date THEN effective_date END DESC NULLS LAST,snapshot_date DESC,source_sha256) = 1;
        """)
        current = one(db,f"""
          SELECT (SELECT count(DISTINCT dataset_id) FROM recent_keys) AS datasets_with_recent_files,
            (SELECT count(*) FROM recent) AS plausible_candidate_rows,
            (SELECT count(*) FROM recent WHERE unit_key IS NOT NULL) AS candidate_rows_with_unit_key,
            (SELECT count(*) FROM current_units) AS distinct_identifiable_candidate_units,
            (SELECT count(*) FROM current_units WHERE explicit_apartment) AS identifiable_explicit_apartments,
            (SELECT count(*) FROM current_units WHERE property='') AS identifiable_unknown_type,
            (SELECT count(*) FROM current_units WHERE offer_status='') AS identifiable_unknown_status,
            (SELECT count(*) FROM current_units WHERE resolved_district IS NULL) AS identifiable_missing_district,
            (SELECT count(DISTINCT resolved_district) FROM current_units) AS districts_represented,
            (SELECT count(DISTINCT developer_key) FROM current_units) AS developer_keys,
            (SELECT count(*) FROM (SELECT DISTINCT dataset_id,st,bn,project,area_m2,price_pln,price_per_m2 FROM recent WHERE unit_key IS NULL)) AS distinct_unidentified_candidate_rows,
            (SELECT count(*) FROM (SELECT unit_key FROM recent WHERE unit_key IS NOT NULL GROUP BY unit_key HAVING count(DISTINCT price_per_m2)>1)) AS unit_keys_with_multiple_reported_prices,
            (SELECT count(*) FROM (SELECT unit_key FROM (SELECT *, CASE WHEN effective_date<=snapshot_date THEN effective_date END AS valid_effective FROM recent WHERE unit_key IS NOT NULL
                 QUALIFY valid_effective IS NOT DISTINCT FROM max(valid_effective) OVER (PARTITION BY unit_key)) GROUP BY unit_key HAVING count(DISTINCT price_per_m2)>1 AND (max(price_per_m2)-min(price_per_m2))/max(price_per_m2)>0.02)) AS latest_effective_price_conflict_over_2pct,
            (SELECT count(*) FROM current_units WHERE relative_price_difference>0.02) AS identifiable_price_disagreement_over_2pct,
            (SELECT count(*) FROM current_units WHERE relative_price_difference IS NOT NULL) AS identifiable_cross_price_checks,
            (SELECT count(*) FROM current_units WHERE area_derived) AS identifiable_derived_area,
            (SELECT count(*) FROM current_units WHERE rooms IS NOT NULL) AS identifiable_rooms_present,
            (SELECT count(*) FROM current_units WHERE floor IS NOT NULL) AS identifiable_floor_present,
            (SELECT count(*) FROM current_units WHERE location_conflict) AS identifiable_coordinate_address_conflict,
            (SELECT median(price_per_m2) FROM current_units) AS median_price_per_m2,
            (SELECT count(*) FROM current_units WHERE effective_date>snapshot_date) AS future_effective_dates,
            (SELECT count(*) FROM current_units WHERE snapshot_date=DATE '{day}') AS units_from_same_day_source
        """)
        summary['current_windows'][day] = current
        export(db,out,f'district_coverage_{day}',"""
          SELECT coalesce(resolved_district,'Unknown') AS district,count(*) AS identifiable_candidate_units,
             count(*) FILTER(explicit_apartment) AS explicit_apartments, count(DISTINCT developer_key) AS developer_keys,
             median(price_per_m2) AS median_price_per_m2,median(area_m2) AS median_area_m2
          FROM current_units GROUP BY 1 ORDER BY identifiable_candidate_units DESC
        """)
    summary['rcn_archive'] = one(db,"""
      SELECT count(*) AS records, count(DISTINCT transaction_id) AS transactions,
        count(*) FILTER(market='primary') AS primary_records, count(*) FILTER(market='secondary') AS secondary_records,
        count(*) FILTER(market='unknown') AS unknown_market, count(*) FILTER(usable_basic) AS usable_basic,
        count(*) FILTER(candidate_standard_sale) AS candidate_standard_sales,
        count(*) FILTER(district IS NOT NULL) AS district_present,
        count(*) FILTER(longitude IS NOT NULL AND latitude IS NOT NULL) AS coordinates_present,
        count(*) FILTER(street IS NOT NULL AND building IS NOT NULL) AS addresses_present,
        min(try_cast(deed_date AS DATE)) FILTER(valid_date) AS first_deed_date,max(try_cast(deed_date AS DATE)) FILTER(valid_date) AS last_deed_date,
        count(*) FILTER(NOT coalesce(valid_date,false)) AS invalid_deed_dates,
        count(*)-count(DISTINCT transaction_id||'|'||property_id||'|'||unit_id) AS duplicate_composite_keys
      FROM rcn_archive
    """)
    summary['rcn_gus_comparison'] = []
    gus = {2024: (8712,15683,15849),2025: (15925,15976,16224)}
    for year, (primary_benchmark,secondary_benchmark,price_benchmark) in gus.items():
        local = one(db,f"""
          SELECT count(*) FILTER(usable_basic AND market='primary') AS primary,
                 count(*) FILTER(usable_basic AND market='secondary') AS secondary,
                 sum(price_pln) FILTER(usable_basic)/sum(area_m2) FILTER(usable_basic) AS price_weighted_by_area,
                 count(*) FILTER(candidate_standard_sale) AS candidate_standard_sales
          FROM rcn_archive WHERE year={year}
        """)
        local.update(year=year,reported_gus_primary=primary_benchmark,reported_gus_secondary=secondary_benchmark,
                     reported_gus_free_market_price_per_m2=price_benchmark,
                     combined_count_ratio_pct=round(100*(local['primary']+local['secondary'])/(primary_benchmark+secondary_benchmark),2),
                     interpretation='GUS counts concern market sales and a reporting cutoff; local archive contains raw market-coded residential records. Counts are not identical eligibility populations.',
                     bdl_metadata='https://bdl.stat.gov.pl/bdl/dane/podgrup/temat/48/597/3783',
                     bdl_counts_reported_by=['https://www.royalproperty.com.pl/blog/ceny-transakcyjne-mieszkan-warszawa-2025-gus-bdl-wynagrodzenia-liczba-transakcji-kupujacy-premium-2026/', 'https://handshake.pl/rynek-w-liczbach/warszawa.html'],
                     gus_price_release='https://publikacje.new.stat.gov.pl/sites/default/files/2026-12/obrot_nieruchomosciami_w_warszawie_w_2025_ang.pdf')
        summary['rcn_gus_comparison'].append(local)
    wfs = data/'rcn/wfs/changes.parquet'
    if wfs.exists():
        db.execute(f"CREATE TEMP VIEW wfs AS SELECT * FROM read_parquet({sql_path(wfs)})")
        db.execute("""
          CREATE TEMP VIEW wfs_additions AS SELECT w.* FROM wfs w WHERE w.transaction_id IS NOT NULL AND w.cadastral_id IS NOT NULL
             AND NOT EXISTS (SELECT 1 FROM rcn_archive a WHERE a.transaction_id=w.transaction_id AND a.cadastral_id=w.cadastral_id)
        """)
        summary['rcn_wfs'] = one(db,"""
          SELECT (SELECT count(*) FROM wfs) AS stored_changes,
            (SELECT count(*) FROM wfs_additions) AS identifiable_additions,
            (SELECT count(*) FROM wfs_additions WHERE market='primary') AS additional_primary,
            (SELECT count(*) FROM wfs_additions WHERE market='secondary') AS additional_secondary,
            (SELECT count(*) FROM wfs_additions WHERE usable_basic) AS additional_usable_basic,
            (SELECT max(try_cast(deed_date AS DATE)) FROM wfs) AS latest_deed_date,
            (SELECT count(*) FROM wfs WHERE transaction_id IS NULL OR cadastral_id IS NULL) AS incomplete_join_keys
        """)
        summary['rcn_source_freshness'] = json.loads((data/'rcn/wfs/manifest.json').read_text(encoding='utf-8'))
    export(db,out,'rcn_coverage_by_year',"""
      SELECT year,market,count(*) AS records,count(*) FILTER(usable_basic) AS usable_basic,
        count(*) FILTER(district IS NOT NULL) AS district_present,median(price_per_m2) FILTER(usable_basic) AS median_price_per_m2
      FROM rcn_archive GROUP BY 1,2 ORDER BY 1,2
    """)
    export(db,out,'rcn_coverage_by_district',"""
      SELECT coalesce(district,'Unknown') AS district,market,count(*) AS records,count(*) FILTER(usable_basic) AS usable_basic
      FROM rcn_archive GROUP BY 1,2 ORDER BY 1,2
    """)
    export(db,out,'rcn_recent_months',"""
      SELECT date_trunc('month',try_cast(deed_date AS DATE)) AS month,market,count(*) AS records,count(*) FILTER(usable_basic) AS usable_basic
      FROM rcn_archive WHERE try_cast(deed_date AS DATE)>=DATE '2025-01-01' GROUP BY 1,2 ORDER BY 1,2
    """)
    summary['benchmarks'] = {'cbre_2026_q3': {'as_of':'2026-09-30','reported_active_units':16883,'source':'https://www.cbre.pl/insights/figures/warsaw-and-poland-living-figures-q3-2026','interpretation':'Independent market estimate; count ratio only, no verified listing-level intersection.'}, 'obrotomierz_2026_12_13':{'as_of':'2026-12-13','reported_active_units':16837,'source':'https://obrotomierz.pl/dane/ceny-mieszkan/','interpretation':'Same public source family; count comparison only.'}}
    for benchmark in summary['benchmarks'].values():
        candidate = summary['current_windows'].get(benchmark['as_of'])
        if candidate:
            benchmark['identifiable_count_ratio_pct'] = round(100*candidate['distinct_identifiable_candidate_units']/benchmark['reported_active_units'],2)
            benchmark['identifiable_plus_unidentified_candidate_count_ratio_pct'] = round(100*(candidate['distinct_identifiable_candidate_units']+candidate['distinct_unidentified_candidate_rows'])/benchmark['reported_active_units'],2)
    out.joinpath('summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False,default=str),encoding='utf-8')
    db.close()
    print(json.dumps(summary,indent=2,ensure_ascii=False,default=str))


if __name__ == '__main__':
    main()
