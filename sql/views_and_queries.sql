-- View 1: Organizational NPI Clusters Lacking Both MDH and DHS Licenses (With Parcel Enrichment)
DROP VIEW IF EXISTS v_unlicensed_clusters;
CREATE VIEW v_unlicensed_clusters AS
SELECT 
    p.norm_practice_addr,
    p.practice_city,
    COALESCE(pe.use_class_1, 'UNENRICHED') AS land_use,
    COALESCE(pe.homestead, '') AS homestead,
    COALESCE(pe.owner_name, '') AS property_owner,
    COUNT(DISTINCT p.npi) AS org_count,
    COUNT(DISTINCT p.auth_official_last || '|' || p.auth_official_first) AS distinct_officials,
    GROUP_CONCAT(DISTINCT p.legal_business_name) AS entities,
    GROUP_CONCAT(DISTINCT p.taxonomy_desc_1) AS specialties
FROM nppes_providers p
LEFT JOIN mdh_licenses m 
    ON p.norm_practice_addr = m.norm_physical_addr OR p.norm_name = m.norm_name
LEFT JOIN dhs_licenses d 
    ON p.norm_practice_addr = d.norm_addr OR p.norm_name = d.norm_name OR p.norm_name = d.norm_holder
LEFT JOIN parcel_enrichment pe 
    ON p.norm_practice_addr = pe.norm_addr
WHERE p.norm_practice_addr != ''
  AND m.hfid IS NULL
  AND d.license_id IS NULL
  AND p.legal_business_name NOT LIKE '%HOSPITAL%'
  AND p.legal_business_name NOT LIKE '%MAYO%'
  AND p.legal_business_name NOT LIKE '%ALLINA%'
  AND p.legal_business_name NOT LIKE '%FAIRVIEW%'
  AND p.legal_business_name NOT LIKE '%HEALTHPARTNERS%'
  AND p.legal_business_name NOT LIKE '%PARK NICOLLET%'
  AND p.legal_business_name NOT LIKE '%REGIONAL TREATMENT CENTER%'
  AND p.legal_business_name NOT LIKE '%CENTRACARE%'
GROUP BY p.norm_practice_addr, p.practice_city
HAVING org_count >= 3
ORDER BY 
    CASE WHEN UPPER(COALESCE(pe.use_class_1, '')) LIKE '%RESIDENTIAL%' THEN 0 ELSE 1 END,
    org_count DESC;

-- View 2: HHS Grant Recipients vs. MDH Licensure & NPPES Footprint
DROP VIEW IF EXISTS v_grant_licensure_gaps;
CREATE VIEW v_grant_licensure_gaps AS
SELECT 
    a.recipient_uei,
    MAX(a.recipient_name) AS recipient_name,
    MAX(a.recipient_city) AS recipient_city,
    MAX(a.recipient_addr) AS recipient_addr,
    COUNT(DISTINCT a.award_id) AS award_count,
    ROUND(SUM(a.total_obligation), 2) AS total_hhs_funding,
    MAX(m.hfid) AS mdh_hfid,
    MAX(m.license_type) AS mdh_license_type,
    MAX(p.npi) AS matched_npi,
    MAX(p.taxonomy_desc_1) AS nppes_taxonomy
FROM hhs_awards a
LEFT JOIN mdh_licenses m 
    ON a.norm_name = m.norm_name OR a.norm_addr = m.norm_physical_addr
LEFT JOIN nppes_providers p 
    ON a.norm_name = p.norm_name OR a.norm_addr = p.norm_practice_addr
GROUP BY a.recipient_uei
ORDER BY total_hhs_funding DESC;

-- View 3: Medicare Level-5 (99215) E&M Upcoding Skew by Specialty
DROP VIEW IF EXISTS v_medicare_upcoding;
CREATE VIEW v_medicare_upcoding AS
WITH em_totals AS (
    SELECT 
        npi,
        MAX(provider_last_org_name || ', ' || provider_first_name) AS provider_name,
        MAX(provider_city) AS city,
        MAX(provider_type) AS specialty,
        SUM(tot_srvcs) AS total_em_visits,
        SUM(CASE WHEN hcpcs_code = '99215' THEN tot_srvcs ELSE 0 END) AS level5_visits,
        ROUND(SUM(tot_srvcs * avg_medicare_payment), 2) AS total_em_payout
    FROM cms_medicare_billing
    WHERE hcpcs_code IN ('99211', '99212', '99213', '99214', '99215')
    GROUP BY npi
    HAVING total_em_visits >= 50
)
SELECT 
    npi,
    provider_name,
    city,
    specialty,
    total_em_visits,
    level5_visits,
    ROUND((level5_visits * 100.0) / total_em_visits, 1) AS pct_level5,
    total_em_payout
FROM em_totals
WHERE (level5_visits * 100.0) / total_em_visits >= 40.0
ORDER BY pct_level5 DESC, total_em_payout DESC;

-- View 4: Multi-Location MDH Operators Sharing One Mailing Address & Administrator
DROP VIEW IF EXISTS v_mdh_shared_agents;
CREATE VIEW v_mdh_shared_agents AS
SELECT 
    m.norm_mailing_addr,
    COALESCE(pe.use_class_1, 'UNENRICHED') AS mailing_land_use,
    COALESCE(pe.homestead, '') AS homestead,
    COALESCE(pe.owner_name, '') AS property_owner,
    m.administrator_name,
    COUNT(DISTINCT m.norm_physical_addr) AS distinct_locations,
    COUNT(DISTINCT m.hfid) AS total_licenses,
    GROUP_CONCAT(DISTINCT m.facility_name) AS facilities,
    GROUP_CONCAT(DISTINCT TRIM(REPLACE(UPPER(m.physical_city), '.', ''))) AS cities,
    GROUP_CONCAT(DISTINCT m.license_type) AS license_types
FROM mdh_licenses m
LEFT JOIN parcel_enrichment pe 
    ON m.norm_mailing_addr = pe.norm_addr
WHERE m.norm_mailing_addr != ''
GROUP BY m.norm_mailing_addr, m.administrator_name
HAVING distinct_locations >= 2
ORDER BY 
    CASE WHEN UPPER(COALESCE(pe.use_class_1, '')) LIKE '%RESIDENTIAL%' THEN 0 ELSE 1 END,
    distinct_locations DESC,
    total_licenses DESC;

-- View 5: Cross-Registry Operator Footprint (MDH Administrators Who Also Control NPPES NPIs)
DROP VIEW IF EXISTS v_cross_registry_operators;
CREATE VIEW v_cross_registry_operators AS
SELECT 
    UPPER(TRIM(m.administrator_name)) AS person_name,
    COUNT(DISTINCT m.norm_physical_addr) AS mdh_locations,
    COUNT(DISTINCT p.npi) AS nppes_org_npis,
    GROUP_CONCAT(DISTINCT m.facility_name) AS mdh_facilities,
    GROUP_CONCAT(DISTINCT p.legal_business_name) AS nppes_entities,
    GROUP_CONCAT(DISTINCT m.norm_mailing_addr) AS mdh_mailing_addrs
FROM mdh_licenses m
JOIN nppes_providers p 
    ON UPPER(TRIM(m.administrator_name)) = UPPER(TRIM(p.auth_official_first || ' ' || p.auth_official_last))
WHERE m.administrator_name != ''
GROUP BY UPPER(TRIM(m.administrator_name))
HAVING (mdh_locations + nppes_org_npis) >= 3
ORDER BY (mdh_locations + nppes_org_npis) DESC;

-- View 6: Potential Matches Against Active Federal OIG Exclusions (LEIE)
DROP VIEW IF EXISTS v_oig_exclusion_matches;
CREATE VIEW v_oig_exclusion_matches AS
SELECT * FROM (
    SELECT 
        'MDH_ADMINISTRATOR' AS match_source,
        m.administrator_name AS local_name,
        m.facility_name AS local_entity,
        m.physical_city AS local_city,
        o.full_person_name AS oig_name,
        o.mid_name AS oig_mid_name,
        o.address AS oig_address,
        o.state AS oig_state,
        o.dob AS oig_dob,
        o.specialty AS oig_specialty,
        o.excl_type,
        o.excl_date
    FROM mdh_licenses m
    JOIN oig_exclusions o 
        ON UPPER(TRIM(m.administrator_name)) = o.full_person_name
    WHERE o.full_person_name != ''

    UNION ALL

    SELECT 
        'NPPES_AUTH_OFFICIAL' AS match_source,
        TRIM(p.auth_official_first || ' ' || p.auth_official_last) AS local_name,
        p.legal_business_name AS local_entity,
        p.practice_city AS local_city,
        o.full_person_name AS oig_name,
        o.mid_name AS oig_mid_name,
        o.address AS oig_address,
        o.state AS oig_state,
        o.dob AS oig_dob,
        o.specialty AS oig_specialty,
        o.excl_type,
        o.excl_date
    FROM nppes_providers p
    JOIN oig_exclusions o 
        ON UPPER(TRIM(p.auth_official_first || ' ' || p.auth_official_last)) = o.full_person_name
    WHERE o.full_person_name != ''

    UNION ALL

    SELECT 
        'BUSINESS_NAME' AS match_source,
        p.legal_business_name AS local_name,
        p.norm_practice_addr AS local_entity,
        p.practice_city AS local_city,
        o.bus_name AS oig_name,
        '' AS oig_mid_name,
        o.address AS oig_address,
        o.state AS oig_state,
        o.dob AS oig_dob,
        o.specialty AS oig_specialty,
        o.excl_type,
        o.excl_date
    FROM nppes_providers p
    JOIN oig_exclusions o 
        ON p.norm_name = o.norm_bus_name
    WHERE o.norm_bus_name != ''
)
ORDER BY 
    CASE WHEN oig_state = 'MN' THEN 0 ELSE 1 END,
    CASE WHEN match_source = 'BUSINESS_NAME' THEN 0 ELSE 1 END,
    local_name;

-- View 7: Unified Multi-Signal Operator & Entity Risk Scorecard
DROP VIEW IF EXISTS v_entity_scorecard;
CREATE VIEW v_entity_scorecard AS
WITH all_people AS (
    SELECT DISTINCT UPPER(TRIM(administrator_name)) AS person_name
    FROM mdh_licenses
    WHERE administrator_name != ''
    UNION
    SELECT DISTINCT UPPER(TRIM(auth_official_first || ' ' || auth_official_last)) AS person_name
    FROM nppes_providers
    WHERE auth_official_last != ''
),
mdh_stats AS (
    SELECT 
        UPPER(TRIM(m.administrator_name)) AS person_name,
        COUNT(DISTINCT m.norm_physical_addr) AS mdh_locations,
        GROUP_CONCAT(DISTINCT m.facility_name) AS mdh_facilities,
        MAX(CASE WHEN UPPER(COALESCE(pe.use_class_1, '')) LIKE '%RESIDENTIAL%' THEN 1 ELSE 0 END) AS has_residential_mailing
    FROM mdh_licenses m
    LEFT JOIN parcel_enrichment pe ON m.norm_mailing_addr = pe.norm_addr
    GROUP BY UPPER(TRIM(m.administrator_name))
),
nppes_stats AS (
    SELECT 
        UPPER(TRIM(p.auth_official_first || ' ' || p.auth_official_last)) AS person_name,
        COUNT(DISTINCT p.npi) AS nppes_npis,
        GROUP_CONCAT(DISTINCT p.legal_business_name) AS nppes_entities,
        MAX(CASE WHEN uc.norm_practice_addr IS NOT NULL THEN 1 ELSE 0 END) AS in_unlicensed_cluster
    FROM nppes_providers p
    LEFT JOIN v_unlicensed_clusters uc ON p.norm_practice_addr = uc.norm_practice_addr
    GROUP BY UPPER(TRIM(p.auth_official_first || ' ' || p.auth_official_last))
),
oig_stats AS (
    SELECT 
        UPPER(TRIM(local_name)) AS person_name,
        MAX(CASE WHEN oig_state = 'MN' THEN 1 ELSE 0 END) AS oig_mn_match,
        MAX(CASE WHEN oig_state = 'MN' THEN excl_type ELSE '' END) AS oig_excl_code
    FROM v_oig_exclusion_matches
    WHERE match_source IN ('MDH_ADMINISTRATOR', 'NPPES_AUTH_OFFICIAL')
    GROUP BY UPPER(TRIM(local_name))

)
SELECT 
    ap.person_name,
    (
        (CASE WHEN COALESCE(ms.mdh_locations, 0) >= 2 THEN 2 ELSE 0 END) +
        (CASE WHEN COALESCE(ns.nppes_npis, 0) >= 2 THEN 2 ELSE 0 END) +
        (CASE WHEN COALESCE(ms.has_residential_mailing, 0) = 1 THEN 2 ELSE 0 END) +
        (CASE WHEN COALESCE(ns.in_unlicensed_cluster, 0) = 1 THEN 3 ELSE 0 END) +
        (CASE WHEN COALESCE(os.oig_mn_match, 0) = 1 THEN 4 ELSE 0 END)
    ) AS risk_score,
    COALESCE(ms.mdh_locations, 0) AS mdh_locations,
    COALESCE(ns.nppes_npis, 0) AS nppes_npis,
    COALESCE(ms.has_residential_mailing, 0) AS residential_mail_flag,
    COALESCE(ns.in_unlicensed_cluster, 0) AS unlicensed_cluster_flag,
    COALESCE(os.oig_mn_match, 0) AS oig_mn_name_flag,
    COALESCE(os.oig_excl_code, '') AS oig_excl_code,
    COALESCE(ms.mdh_facilities, '') AS mdh_facilities,
    COALESCE(ns.nppes_entities, '') AS nppes_entities
FROM all_people ap
LEFT JOIN mdh_stats ms ON ap.person_name = ms.person_name
LEFT JOIN nppes_stats ns ON ap.person_name = ns.person_name
LEFT JOIN oig_stats os ON ap.person_name = os.person_name
WHERE risk_score >= 3
ORDER BY risk_score DESC, (mdh_locations + nppes_npis) DESC;

-- View 8: Active Providers/Facilities Operating at a Minnesota OIG Excluded Street Address
DROP VIEW IF EXISTS v_oig_address_links;
CREATE VIEW v_oig_address_links AS
SELECT 
    'NPPES_PRACTICE_ADDR' AS link_type,
    p.norm_practice_addr AS shared_address,
    p.legal_business_name AS active_entity,
    TRIM(p.auth_official_first || ' ' || p.auth_official_last) AS active_official,
    p.npi AS active_id,
    COALESCE(NULLIF(o.full_person_name, ''), o.bus_name) AS excluded_party,
    o.specialty AS excluded_specialty,
    o.excl_type,
    o.excl_date
FROM nppes_providers p
JOIN oig_exclusions o 
    ON p.norm_practice_addr = o.norm_address
WHERE o.norm_address != ''

UNION ALL

SELECT 
    'MDH_MAILING_OR_PHYS_ADDR' AS link_type,
    o.norm_address AS shared_address,
    m.facility_name AS active_entity,
    m.administrator_name AS active_official,
    m.hfid AS active_id,
    COALESCE(NULLIF(o.full_person_name, ''), o.bus_name) AS excluded_party,
    o.specialty AS excluded_specialty,
    o.excl_type,
    o.excl_date
FROM mdh_licenses m
JOIN oig_exclusions o 
    ON m.norm_physical_addr = o.norm_address OR m.norm_mailing_addr = o.norm_address
WHERE o.norm_address != '';

-- View 9: Medicare Services-Per-Beneficiary Outliers (3x+ Specialty Peer Average)
DROP VIEW IF EXISTS v_medicare_volume_outliers;
CREATE VIEW v_medicare_volume_outliers AS
WITH peer_baselines AS (
    SELECT 
        provider_type,
        hcpcs_code,
        COUNT(DISTINCT npi) AS peer_count,
        AVG(tot_srvcs * 1.0 / NULLIF(tot_benes, 0)) AS avg_srvcs_per_bene
    FROM cms_medicare_billing
    WHERE hcpcs_code NOT IN ('97110', '97530', '97140', '97112')
    GROUP BY provider_type, hcpcs_code
    HAVING peer_count >= 5
)
SELECT 
    b.npi,
    COALESCE(NULLIF(p.legal_business_name, ''), b.provider_last_org_name || ', ' || b.provider_first_name) AS provider_name,
    b.provider_city AS city,
    b.provider_type AS specialty,
    b.hcpcs_code,
    b.hcpcs_desc,
    b.tot_benes,
    b.tot_srvcs,
    ROUND(b.tot_srvcs * 1.0 / NULLIF(b.tot_benes, 0), 2) AS srvcs_per_bene,
    ROUND(pb.avg_srvcs_per_bene, 2) AS peer_avg_per_bene,
    ROUND((b.tot_srvcs * 1.0 / NULLIF(b.tot_benes, 0)) / NULLIF(pb.avg_srvcs_per_bene, 0), 2) AS peer_multiplier,
    ROUND(b.tot_srvcs * b.avg_medicare_payment, 2) AS est_medicare_payout
FROM cms_medicare_billing b
JOIN peer_baselines pb 
    ON b.provider_type = pb.provider_type AND b.hcpcs_code = pb.hcpcs_code
LEFT JOIN nppes_providers p 
    ON b.npi = p.npi
WHERE (b.tot_srvcs * 1.0 / NULLIF(b.tot_benes, 0)) >= (pb.avg_srvcs_per_bene * 3.0)
  AND b.tot_srvcs >= 50
ORDER BY peer_multiplier DESC, est_medicare_payout DESC;

-- View 10: Non-Active / Conditional / Revoked DHS Licenses Linked to Active NPPES NPIs
DROP VIEW IF EXISTS v_dhs_enforcement_links;
CREATE VIEW v_dhs_enforcement_links AS
SELECT 
    d.license_id,
    d.program_name,
    d.license_holder,
    d.license_type,
    d.license_status,
    d.city,
    d.norm_addr,
    p.npi AS nppes_npi,
    p.legal_business_name AS nppes_entity,
    TRIM(p.auth_official_first || ' ' || p.auth_official_last) AS nppes_official
FROM dhs_licenses d
JOIN nppes_providers p 
    ON d.norm_addr = p.norm_practice_addr 
    OR (d.norm_name != '' AND d.norm_name = p.norm_name)
    OR (d.norm_holder != '' AND d.norm_holder = p.norm_name)
WHERE UPPER(TRIM(d.license_status)) != 'ACTIVE'
ORDER BY 
    CASE 
        WHEN UPPER(d.license_status) LIKE '%REVOK%' OR UPPER(d.license_status) LIKE '%SUSPEND%' THEN 0
        WHEN UPPER(d.license_status) LIKE '%CONDITION%' THEN 1
        ELSE 2 
    END,
    d.program_name;
    
-- View 11: "Phoenix" Entities (New Org NPIs Opened at an Address AFTER DHS Revocation or OIG Exclusion)
DROP VIEW IF EXISTS v_phoenix_entities;
CREATE VIEW v_phoenix_entities AS
WITH prior_actions AS (
    SELECT 
        norm_address AS addr,
        'OIG_EXCLUSION' AS action_source,
        COALESCE(NULLIF(full_person_name, ''), bus_name) AS sanctioned_entity,
        excl_type AS action_detail,
        substr(excl_date, 1, 4) || '-' || substr(excl_date, 5, 2) || '-' || substr(excl_date, 7, 2) AS action_date
    FROM oig_exclusions
    WHERE norm_address != '' AND length(excl_date) = 8

    UNION ALL

    SELECT 
        norm_addr AS addr,
        'DHS_ENFORCEMENT' AS action_source,
        program_name AS sanctioned_entity,
        license_status AS action_detail,
        substr(trim(substr(license_status, instr(license_status, 'as of ') + 6)), 7, 4) || '-' ||
        substr(trim(substr(license_status, instr(license_status, 'as of ') + 6)), 1, 2) || '-' ||
        substr(trim(substr(license_status, instr(license_status, 'as of ') + 6)), 4, 2) AS action_date
    FROM dhs_licenses
    WHERE norm_addr != ''
      AND (UPPER(license_status) LIKE '%REVOK%' OR UPPER(license_status) LIKE '%SUSPEND%')
      AND instr(license_status, 'as of ') > 0
)
SELECT 
    pa.addr AS shared_address,
    pa.action_source,
    pa.sanctioned_entity,
    pa.action_detail,
    pa.action_date,
    p.npi AS new_npi,
    p.legal_business_name AS new_entity,
    TRIM(p.auth_official_first || ' ' || p.auth_official_last) AS new_official,
    p.enumeration_date AS new_npi_date,
    CAST(julianday(p.enumeration_date) - julianday(pa.action_date) AS INTEGER) AS days_after_sanction
FROM prior_actions pa
JOIN nppes_providers p 
    ON pa.addr = p.norm_practice_addr
WHERE p.enumeration_date > pa.action_date
ORDER BY days_after_sanction ASC;
