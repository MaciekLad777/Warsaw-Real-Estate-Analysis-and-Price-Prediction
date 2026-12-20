-- Curated records retain labels, source lineage and quality flags.
-- The model feature contract is an explicit whitelist in the preparation report.
CREATE TEMP TABLE wfs_unique AS
SELECT * FROM wfs
QUALIFY row_number() OVER (
    PARTITION BY transaction_id, cadastral_id ORDER BY source_version DESC, source_key DESC
) = 1;

CREATE TEMP TABLE transaction_reconciled AS
SELECT
    'archive:' || sha256(concat_ws('|', a.transaction_id, a.property_id, a.unit_id)) AS transaction_key,
    a.transaction_id, a.property_id, a.unit_id, a.cadastral_id,
    try_cast(coalesce(w.deed_date, a.deed_date) AS DATE) AS deed_date,
    coalesce(nullif(w.market, ''), a.market) AS market,
    coalesce(nullif(w.deal_type, ''), a.deal_type) AS deal_type,
    coalesce(nullif(w.share, ''), a.share) AS ownership_share,
    coalesce(w.price_pln, a.price_pln) AS price_pln,
    CASE WHEN w.price_pln IS NOT NULL THEN 'wfs_unit' ELSE a.price_source END AS price_source,
    coalesce(w.area_m2, a.area_m2) AS area_m2,
    coalesce(w.rooms, a.rooms) AS rooms,
    coalesce(w.floor, a.floor) AS floor,
    coalesce(w.longitude, a.longitude) AS longitude,
    coalesce(w.latitude, a.latitude) AS latitude,
    coalesce(w.district, a.district) AS district,
    CASE WHEN w.district IS NOT NULL THEN 'wfs' ELSE a.district_source END AS district_source,
    a.street, a.building, a.source_archive,
    CASE WHEN w.source_key IS NOT NULL THEN 'archive_with_wfs_revision' ELSE 'archive' END AS source_kind,
    w.source_version AS registry_version,
    w.source_key AS wfs_source_key,
    CASE WHEN w.source_key IS NOT NULL THEN a.price_pln END AS original_archive_price_pln,
    CASE WHEN w.price_pln IS NOT NULL AND a.price_pln IS NOT NULL THEN abs(w.price_pln-a.price_pln)>1 ELSE false END AS wfs_price_changed
FROM rcn_archive a
LEFT JOIN wfs_unique w ON a.transaction_id=w.transaction_id AND a.cadastral_id=w.cadastral_id
UNION ALL
SELECT 'wfs:' || w.source_key, w.transaction_id, NULL, NULL, w.cadastral_id,
    try_cast(w.deed_date AS DATE), w.market, w.deal_type, w.share, w.price_pln, 'wfs_unit',
    w.area_m2, w.rooms, w.floor, w.longitude, w.latitude, w.district, 'wfs',
    NULL, NULL, NULL, 'wfs_addition', w.source_version, w.source_key, NULL, false
FROM wfs_unique w
WHERE w.transaction_id IS NOT NULL AND w.cadastral_id IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM rcn_archive a WHERE a.transaction_id=w.transaction_id AND a.cadastral_id=w.cadastral_id);

CREATE TEMP TABLE prepared_transactions AS
WITH base AS (
    SELECT *, CASE WHEN price_pln>0 AND area_m2>0 THEN price_pln/area_m2 END AS target_price_per_m2,
       coalesce(deed_date BETWEEN DATE '2006-01-01' AND (SELECT as_of FROM config),false) AS valid_deed_date,
       coalesce(market IN ('primary','secondary'),false) AS known_market,
       coalesce(deal_type IN ('1','wolnyRynek'),false) AS known_free_market,
       coalesce(ownership_share='1/1',false) AS known_full_share,
       coalesce(nullif(deal_type,'') IS NULL OR deal_type IN ('1','wolnyRynek'),false) AS free_or_unspecified,
       coalesce(nullif(ownership_share,'') IS NULL OR ownership_share='1/1',false) AS full_or_unspecified,
       coalesce(longitude BETWEEN 20.7 AND 21.4 AND latitude BETWEEN 52.0 AND 52.5,false) AS usable_coordinates
    FROM transaction_reconciled
), classified AS (
    SELECT *, coalesce(valid_deed_date AND known_market AND price_pln>0 AND area_m2>0,false) AS basic_eligible,
       coalesce(target_price_per_m2 BETWEEN 500 AND 100000 AND area_m2 BETWEEN 10 AND 500,false) AS plausible_bounds
    FROM base
)
SELECT *, basic_eligible AND plausible_bounds AND free_or_unspecified AND full_or_unspecified AS broad_eligible,
    basic_eligible AND plausible_bounds AND known_free_market AND known_full_share AS strict_eligible,
    CASE
       WHEN NOT valid_deed_date THEN 'invalid_deed_date'
       WHEN NOT known_market THEN 'unknown_market'
       WHEN NOT basic_eligible THEN 'invalid_price_or_area'
       WHEN NOT plausible_bounds THEN 'outside_broad_price_area_bounds'
       WHEN NOT free_or_unspecified THEN 'known_non_free_market'
       WHEN NOT full_or_unspecified THEN 'fractional_share'
       WHEN NOT known_free_market OR NOT known_full_share THEN 'broad_only_unspecified_sale_terms'
       ELSE 'strict_candidate'
    END AS eligibility_reason
FROM classified;

-- Keep one reproducible source lineage record per distinct document/date.
CREATE TEMP TABLE resource_provenance AS
SELECT l.dataset_id, try_cast(l.date AS DATE) AS snapshot_date, l.sha256,
    l.resource_id, c.date_field, c.url,
    regexp_extract(t.filename, '[^/\\\\]+$') AS retrieval_batch
FROM ledger l
JOIN catalog c ON c.resource_id=l.resource_id
JOIN (SELECT * FROM attempts QUALIFY row_number() OVER (PARTITION BY resource_id ORDER BY attempt DESC,filename DESC)=1) t
    ON t.resource_id=l.resource_id
WHERE l.status='parsed' AND l.warsaw_rows>0 AND try_cast(l.date AS DATE) IS NOT NULL
QUALIFY row_number() OVER (PARTITION BY l.dataset_id,try_cast(l.date AS DATE),l.sha256 ORDER BY try_cast(l.resource_id AS BIGINT) DESC, l.resource_id DESC)=1;

CREATE TEMP TABLE report_weeks AS
SELECT cast(week AS DATE) AS week_end
FROM generate_series(
    (SELECT date_trunc('week', min(snapshot_date)) + INTERVAL '6 days' FROM snapshots),
    (SELECT date_trunc('week',as_of)+INTERVAL '6 days' FROM config),
    INTERVAL '7 days'
) AS dates(week)
WHERE cast(week AS DATE)<=(SELECT as_of FROM config);

-- Last observed source day within a 14-day window. Several documents may
-- legitimately belong to the same dataset and day, so keep every distinct hash.
CREATE TEMP TABLE week_documents AS
SELECT w.week_end, r.*, date_diff('day', r.snapshot_date, w.week_end) AS source_age_days
FROM report_weeks w JOIN resource_provenance r
  ON r.snapshot_date BETWEEN w.week_end-INTERVAL '13 days' AND w.week_end
QUALIFY r.snapshot_date=max(r.snapshot_date) OVER (PARTITION BY w.week_end,r.dataset_id);

CREATE TEMP TABLE week_candidate_rows AS
SELECT s.week_end,s.snapshot_date,s.source_age_days,s.resource_id,s.date_field,s.retrieval_batch,s.url,
    p.dataset_id,p.source_sha256,p.developer_key,p.unit_id,p.unit_key,p.investment,p.street,p.building,p.st,p.bn,p.project,
    p.property_type,p.explicit_apartment,p.offer_status,p.effective_date,p.price_pln,p.price_per_m2,p.area_m2,p.area_derived,
    p.rooms,p.floor,p.longitude,p.latitude,p.resolved_district AS district,p.district_source,p.location_conflict,
    p.relative_price_difference,
    CASE WHEN p.unit_key IS NULL THEN 'unidentified'
         WHEN p.developer_key IS NOT NULL AND p.st<>'' AND p.bn<>'' THEN 'developer_address_unit'
         ELSE 'source_scoped_unit' END AS identity_quality,
    coalesce(p.longitude BETWEEN 20.7 AND 21.4 AND p.latitude BETWEEN 52.0 AND 52.5 AND NOT coalesce(p.location_conflict,false),false) AS usable_coordinates
FROM week_documents s JOIN price p ON s.dataset_id=p.dataset_id AND s.sha256=p.source_sha256
WHERE p.plausible AND NOT p.explicitly_unavailable
    AND (p.effective_date IS NULL OR p.effective_date<=s.snapshot_date);

CREATE TEMP TABLE unit_candidates AS
SELECT * FROM week_candidate_rows WHERE unit_key IS NOT NULL
QUALIFY effective_date IS NOT DISTINCT FROM max(effective_date) OVER (PARTITION BY week_end,unit_key);

CREATE TEMP TABLE unit_conflicts AS
SELECT week_end,unit_key,count(*) AS matching_rows,count(DISTINCT dataset_id) AS matching_datasets,
    count(DISTINCT price_per_m2) AS distinct_latest_prices,
    (max(price_per_m2)-min(price_per_m2))/max(price_per_m2) AS relative_latest_price_spread
FROM unit_candidates GROUP BY 1,2;

CREATE TEMP TABLE prepared_weekly_offers AS
SELECT r.*, c.matching_rows,c.matching_datasets,c.distinct_latest_prices,c.relative_latest_price_spread,
    c.relative_latest_price_spread>0.02 AS latest_price_conflict,
    r.offer_status<>'' AS reported_status_present
FROM unit_candidates r JOIN unit_conflicts c USING(week_end,unit_key)
QUALIFY row_number() OVER (PARTITION BY r.week_end,r.unit_key
    ORDER BY r.snapshot_date DESC, r.source_sha256, r.dataset_id, r.price_per_m2, r.price_pln NULLS LAST,
             r.area_m2, r.unit_id, r.resource_id)=1;

CREATE TEMP TABLE weekly_coverage AS
WITH docs AS (
    SELECT week_end,count(DISTINCT dataset_id) AS observed_datasets,count(*) AS latest_documents,
           count(*) FILTER(source_age_days>7) AS documents_older_than_seven_days
    FROM week_documents GROUP BY 1
), rows AS (
    SELECT week_end,count(*) AS plausible_candidate_rows,count(*) FILTER(unit_key IS NULL) AS unidentified_candidate_rows
    FROM week_candidate_rows GROUP BY 1
), unidentified AS (
    SELECT week_end,count(*) AS distinct_unidentified_candidates FROM (
        SELECT DISTINCT week_end,dataset_id,st,bn,project,area_m2,price_pln,price_per_m2
        FROM week_candidate_rows WHERE unit_key IS NULL
    ) GROUP BY 1
), units AS (
    SELECT week_end,count(*) AS identifiable_candidates,count(*) FILTER(explicit_apartment) AS explicitly_residential_candidates,
      count(*) FILTER(district IS NOT NULL) AS identified_with_district,
      count(*) FILTER(usable_coordinates) AS identified_with_usable_coordinates,
      count(*) FILTER(area_derived) AS identified_derived_area,
      count(*) FILTER(reported_status_present) AS identified_with_status,
      count(*) FILTER(latest_price_conflict) AS identified_price_conflicts,
      median(price_per_m2) AS median_candidate_price_per_m2
    FROM prepared_weekly_offers GROUP BY 1
)
SELECT w.week_end, coalesce(d.observed_datasets,0) AS observed_datasets, coalesce(d.latest_documents,0) AS latest_documents,
    coalesce(d.documents_older_than_seven_days,0) AS documents_older_than_seven_days,
    coalesce(r.plausible_candidate_rows,0) AS plausible_candidate_rows,
    coalesce(r.unidentified_candidate_rows,0) AS unidentified_candidate_rows,
    coalesce(i.distinct_unidentified_candidates,0) AS distinct_unidentified_candidates,
    coalesce(u.identifiable_candidates,0) AS identifiable_candidates,
    coalesce(u.explicitly_residential_candidates,0) AS explicitly_residential_candidates,
    coalesce(u.identified_with_district,0) AS identified_with_district,
    coalesce(u.identified_with_usable_coordinates,0) AS identified_with_usable_coordinates,
    coalesce(u.identified_derived_area,0) AS identified_derived_area,
    coalesce(u.identified_with_status,0) AS identified_with_status,
    coalesce(u.identified_price_conflicts,0) AS identified_price_conflicts,
    u.median_candidate_price_per_m2
FROM report_weeks w LEFT JOIN docs d USING(week_end) LEFT JOIN rows r USING(week_end)
LEFT JOIN unidentified i USING(week_end) LEFT JOIN units u USING(week_end);
