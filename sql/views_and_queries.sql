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
LEFT JOIN parcel_enrichment pe 
    ON p.norm_practice_addr = pe.norm_addr
WHERE p.norm_practice_addr != ''
  AND NOT EXISTS (
      SELECT 1 FROM mdh_licenses m 
      WHERE m.norm_physical_addr = p.norm_practice_addr
  )
  AND NOT EXISTS (
      SELECT 1 FROM mdh_licenses m 
      WHERE p.norm_name != '' AND m.norm_name = p.norm_name
  )
  AND NOT EXISTS (
      SELECT 1 FROM dhs_licenses d 
      WHERE d.norm_addr = p.norm_practice_addr
  )
  AND NOT EXISTS (
      SELECT 1 FROM dhs_licenses d 
      WHERE p.norm_name != '' AND d.norm_name = p.norm_name
  )
  AND NOT EXISTS (
      SELECT 1 FROM dhs_licenses d 
      WHERE p.norm_name != '' AND d.norm_holder = p.norm_name
  )
  AND p.legal_business_name NOT LIKE '%HOSPITAL%'
  AND p.legal_business_name NOT LIKE '%MAYO%'
  AND p.legal_business_name NOT LIKE '%ALLINA%'
  AND p.legal_business_name NOT LIKE '%FAIRVIEW%'
  AND p.legal_business_name NOT LIKE '%HEALTHPARTNERS%'
  AND p.legal_business_name NOT LIKE '%PARK NICOLLET%'
  AND p.legal_business_name NOT LIKE '%REGIONAL TREATMENT CENTER%'
  AND p.legal_business_name NOT LIKE '%CENTRACARE%'
  AND COALESCE(p.taxonomy_desc_1, '') NOT LIKE '%Dentist%'
  AND COALESCE(p.taxonomy_desc_1, '') NOT LIKE '%Dental%'
  AND COALESCE(p.taxonomy_desc_1, '') NOT LIKE '%Mass Immunizer%'
  AND COALESCE(p.taxonomy_desc_1, '') NOT LIKE '%Centralized Flu%'
  AND COALESCE(p.taxonomy_desc_1, '') NOT LIKE '%Pharmacy%'
  AND p.legal_business_name NOT LIKE '%WALMART%'
  AND p.legal_business_name NOT LIKE '%COSTCO%'
  AND p.legal_business_name NOT LIKE '%HY-VEE%'
  AND p.legal_business_name NOT LIKE '%WALGREENS%'
  AND p.legal_business_name NOT LIKE '%CVS%'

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

-- View 6: Potential Matches Against Federal OIG Exclusion List (MN-Anchored or Exact NPI)
DROP VIEW IF EXISTS v_oig_exclusion_matches;
CREATE VIEW v_oig_exclusion_matches AS
WITH local_people AS (
    SELECT 
        'NPPES_OFFICIAL' AS match_source,
        UPPER(TRIM(auth_official_first || ' ' || auth_official_last)) AS local_name,
        legal_business_name AS local_entity,
        practice_city AS local_city,
        npi AS local_id
    FROM nppes_providers
    WHERE auth_official_first != '' AND auth_official_last != ''

    UNION ALL

    SELECT 
        'MDH_ADMIN' AS match_source,
        UPPER(TRIM(administrator_name)) AS local_name,
        facility_name AS local_entity,
        physical_city AS local_city,
        hfid AS local_id
    FROM mdh_licenses
    WHERE administrator_name != ''

    UNION ALL

    SELECT 
        'DHS_HOLDER' AS match_source,
        UPPER(TRIM(license_holder)) AS local_name,
        program_name AS local_entity,
        city AS local_city,
        license_id AS local_id
    FROM dhs_licenses
    WHERE license_holder != ''
)
SELECT DISTINCT
    lp.match_source,
    lp.local_name,
    lp.local_entity,
    lp.local_city,
    lp.local_id,
    COALESCE(NULLIF(o.full_person_name, ''), o.bus_name) AS oig_name,
    o.mid_name AS oig_mid_name,
    o.address AS oig_address,
    o.state AS oig_state,
    o.dob AS oig_dob,
    o.specialty AS oig_specialty,
    o.excl_type,
    o.excl_date
FROM local_people lp
JOIN oig_exclusions o
    ON lp.local_name = UPPER(TRIM(o.full_person_name))
WHERE lp.local_name != ''
  AND (
      o.state = 'MN'
      OR (o.npi != '' AND o.npi = lp.local_id)
  )
ORDER BY o.excl_date DESC, lp.local_name;

-- View 7: Unified Multi-Signal Operator & Entity Risk Scorecard (Residential-Weighted)
DROP VIEW IF EXISTS v_entity_scorecard;
CREATE VIEW v_entity_scorecard AS
WITH operator_base AS (
    SELECT 
        UPPER(TRIM(auth_official_first || ' ' || auth_official_last)) AS person_name,
        COUNT(DISTINCT npi) AS nppes_npis,
        GROUP_CONCAT(DISTINCT legal_business_name) AS nppes_entities,
        MAX(CASE WHEN norm_practice_addr IN (SELECT norm_practice_addr FROM v_unlicensed_clusters) THEN 1 ELSE 0 END) AS unlicensed_cluster_flag
    FROM nppes_providers
    WHERE auth_official_first != '' AND auth_official_last != ''
    GROUP BY person_name
),
mdh_ops AS (
    SELECT 
        UPPER(TRIM(m.administrator_name)) AS person_name,
        COUNT(DISTINCT m.hfid) AS mdh_locations,
        GROUP_CONCAT(DISTINCT m.facility_name) AS mdh_facilities,
        MAX(CASE WHEN UPPER(COALESCE(pe.use_class_1, '')) LIKE '%RESIDENTIAL%' THEN 1 ELSE 0 END) AS residential_mail_flag
    FROM mdh_licenses m
    LEFT JOIN parcel_enrichment pe ON m.norm_mailing_addr = pe.norm_addr
    WHERE m.administrator_name != ''
    GROUP BY person_name
),
oig_hits AS (
    SELECT 
        local_name AS person_name,
        MAX(excl_type) AS oig_excl_code
    FROM v_oig_exclusion_matches
    GROUP BY local_name
),
all_people AS (
    SELECT person_name FROM operator_base
    UNION
    SELECT person_name FROM mdh_ops
)
SELECT 
    ap.person_name,
    (
        (CASE WHEN COALESCE(mo.mdh_locations, 0) >= 3 AND COALESCE(mo.residential_mail_flag, 0) = 1 THEN 3 ELSE 0 END) +
        (CASE WHEN COALESCE(ob.nppes_npis, 0) >= 3 THEN 2 ELSE 0 END) +
        (CASE WHEN COALESCE(mo.residential_mail_flag, 0) = 1 THEN 2 ELSE 0 END) +
        (CASE WHEN COALESCE(ob.unlicensed_cluster_flag, 0) = 1 THEN 3 ELSE 0 END) +
        (CASE WHEN oh.oig_excl_code IS NOT NULL THEN 4 ELSE 0 END)
    ) AS risk_score,
    COALESCE(mo.mdh_locations, 0) AS mdh_locations,
    COALESCE(ob.nppes_npis, 0) AS nppes_npis,
    COALESCE(mo.residential_mail_flag, 0) AS residential_mail_flag,
    COALESCE(ob.unlicensed_cluster_flag, 0) AS unlicensed_cluster_flag,
    CASE WHEN oh.oig_excl_code IS NOT NULL THEN 1 ELSE 0 END AS oig_mn_name_flag,
    COALESCE(oh.oig_excl_code, '') AS oig_excl_code,
    COALESCE(mo.mdh_facilities, '') AS mdh_facilities,
    COALESCE(ob.nppes_entities, '') AS nppes_entities
FROM all_people ap
LEFT JOIN operator_base ob ON ap.person_name = ob.person_name
LEFT JOIN mdh_ops mo ON ap.person_name = mo.person_name
LEFT JOIN oig_hits oh ON ap.person_name = oh.person_name
WHERE risk_score >= 4
    AND COALESCE(ob.nppes_npis, 0) < 12
ORDER BY risk_score DESC, nppes_npis DESC, mdh_locations DESC;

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
WITH dhs_non_active AS (
    SELECT * FROM dhs_licenses
    WHERE UPPER(TRIM(license_status)) != 'ACTIVE'
),
matched AS (
    SELECT d.license_id, d.program_name, d.license_holder, d.license_type, d.license_status, d.city, d.norm_addr,
           p.npi AS nppes_npi, p.legal_business_name AS nppes_entity,
           TRIM(p.auth_official_first || ' ' || p.auth_official_last) AS nppes_official
    FROM dhs_non_active d
    JOIN nppes_providers p ON d.norm_addr != '' AND d.norm_addr = p.norm_practice_addr

    UNION

    SELECT d.license_id, d.program_name, d.license_holder, d.license_type, d.license_status, d.city, d.norm_addr,
           p.npi AS nppes_npi, p.legal_business_name AS nppes_entity,
           TRIM(p.auth_official_first || ' ' || p.auth_official_last) AS nppes_official
    FROM dhs_non_active d
    JOIN nppes_providers p ON d.norm_name != '' AND d.norm_name = p.norm_name

    UNION

    SELECT d.license_id, d.program_name, d.license_holder, d.license_type, d.license_status, d.city, d.norm_addr,
           p.npi AS nppes_npi, p.legal_business_name AS nppes_entity,
           TRIM(p.auth_official_first || ' ' || p.auth_official_last) AS nppes_official
    FROM dhs_non_active d
    JOIN nppes_providers p ON d.norm_holder != '' AND d.norm_holder = p.norm_name
)
SELECT * FROM matched
ORDER BY 
    CASE 
        WHEN UPPER(license_status) LIKE '%REVOK%' OR UPPER(license_status) LIKE '%SUSPEND%' THEN 0
        WHEN UPPER(license_status) LIKE '%CONDITION%' THEN 1
        ELSE 2 
    END,
    program_name;
    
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

-- View 12: Funded Compliance Risks (Entities With Actual Medicare or HHS Payouts + Red Flags)
DROP VIEW IF EXISTS v_funded_compliance_risks;
CREATE VIEW v_funded_compliance_risks AS
WITH cms_totals AS (
    SELECT 
        npi,
        MAX(provider_last_org_name) AS cms_name,
        MAX(provider_type) AS specialty,
        ROUND(SUM(tot_srvcs * avg_medicare_payment), 2) AS est_medicare_payout
    FROM cms_medicare_billing
    GROUP BY npi
),
medicare_funded AS (
    SELECT 
        'MEDICARE_PART_B' AS funding_source,
        c.npi AS entity_id,
        COALESCE(NULLIF(p.legal_business_name, ''), c.cms_name) AS entity_name,
        TRIM(COALESCE(p.auth_official_first, '') || ' ' || COALESCE(p.auth_official_last, '')) AS official_name,
        COALESCE(p.norm_practice_addr, '') AS address,
        c.specialty,
        c.est_medicare_payout AS total_funding_usd,
        TRIM(
            (CASE WHEN uc.norm_practice_addr IS NOT NULL THEN 'Unlicensed_Cluster ' ELSE '' END) ||
            (CASE WHEN oa.shared_address IS NOT NULL THEN 'OIG_Shared_Addr ' ELSE '' END) ||
            (CASE WHEN om.local_id IS NOT NULL THEN 'OIG_Official_Match ' ELSE '' END) ||
            (CASE WHEN de.norm_addr IS NOT NULL THEN 'DHS_Revoked_Suspended ' ELSE '' END) ||
            (CASE WHEN px.new_npi IS NOT NULL THEN 'Phoenix_Post_Sanction ' ELSE '' END)
        ) AS active_flags
    FROM cms_totals c
    JOIN nppes_providers p ON c.npi = p.npi
        LEFT JOIN (SELECT DISTINCT norm_practice_addr FROM v_unlicensed_clusters) uc ON p.norm_practice_addr = uc.norm_practice_addr
        LEFT JOIN (SELECT DISTINCT shared_address FROM v_oig_address_links) oa ON p.norm_practice_addr = oa.shared_address
        LEFT JOIN (SELECT DISTINCT local_id FROM v_oig_exclusion_matches WHERE match_source = 'NPPES_OFFICIAL') om ON p.npi = om.local_id
        LEFT JOIN (SELECT DISTINCT norm_addr FROM v_dhs_enforcement_links) de ON p.norm_practice_addr = de.norm_addr
        LEFT JOIN (SELECT DISTINCT new_npi FROM v_phoenix_entities) px ON p.npi = px.new_npi

    WHERE c.est_medicare_payout > 0
      AND (
          uc.norm_practice_addr IS NOT NULL OR
          oa.shared_address IS NOT NULL OR
          om.local_id IS NOT NULL OR
          de.norm_addr IS NOT NULL OR
          px.new_npi IS NOT NULL
      )
),
grant_funded AS (
    SELECT 
        'HHS_FEDERAL_GRANT' AS funding_source,
        COALESCE(NULLIF(recipient_uei, ''), recipient_name) AS entity_id,
        recipient_name AS entity_name,
        '' AS official_name,
        recipient_addr AS address,
        'Federal HHS Grant / Award' AS specialty,
        total_hhs_funding AS total_funding_usd,
        'Unlicensed_HHS_Grant_Recipient' AS active_flags
    FROM v_grant_licensure_gaps
    WHERE total_hhs_funding > 0
      AND mdh_hfid IS NULL
)
SELECT * FROM medicare_funded
UNION ALL
SELECT * FROM grant_funded
ORDER BY total_funding_usd DESC;
