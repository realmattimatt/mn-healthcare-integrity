-- View 1: Organizational NPI Clusters Lacking an Active MDH License
DROP VIEW IF EXISTS v_unlicensed_clusters;
CREATE VIEW v_unlicensed_clusters AS
SELECT 
    p.norm_practice_addr,
    p.practice_city,
    COUNT(DISTINCT p.npi) AS org_count,
    COUNT(DISTINCT p.auth_official_last || '|' || p.auth_official_first) AS distinct_officials,
    GROUP_CONCAT(DISTINCT p.legal_business_name) AS entities,
    GROUP_CONCAT(DISTINCT p.taxonomy_desc_1) AS specialties
FROM nppes_providers p
LEFT JOIN mdh_licenses m 
    ON p.norm_practice_addr = m.norm_physical_addr OR p.norm_name = m.norm_name
WHERE p.norm_practice_addr != ''
  AND m.hfid IS NULL
  AND p.legal_business_name NOT LIKE '%HOSPITAL%'
  AND p.legal_business_name NOT LIKE '%MAYO%'
  AND p.legal_business_name NOT LIKE '%ALLINA%'
  AND p.legal_business_name NOT LIKE '%FAIRVIEW%'
  AND p.legal_business_name NOT LIKE '%HEALTHPARTNERS%'
  AND p.legal_business_name NOT LIKE '%PARK NICOLLET%'
  AND p.legal_business_name NOT LIKE '%REGIONAL TREATMENT CENTER%'
GROUP BY p.norm_practice_addr, p.practice_city
HAVING org_count >= 3
ORDER BY org_count DESC;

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
    norm_mailing_addr,
    administrator_name,
    COUNT(DISTINCT norm_physical_addr) AS distinct_locations,
    COUNT(DISTINCT hfid) AS total_licenses,
    GROUP_CONCAT(DISTINCT facility_name) AS facilities,
    GROUP_CONCAT(DISTINCT physical_city) AS cities,
    GROUP_CONCAT(DISTINCT license_type) AS license_types
FROM mdh_licenses
WHERE norm_mailing_addr != ''
GROUP BY norm_mailing_addr, administrator_name
HAVING distinct_locations >= 2
ORDER BY distinct_locations DESC, total_licenses DESC;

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
