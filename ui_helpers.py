import urllib.parse
import pandas as pd
import streamlit as st
import sqlite3
from datetime import datetime

DISPLAY_LABELS = {
    "norm_addr": "Normalized Address",
    "norm_practice_addr": "Practice Address",
    "norm_mailing_addr": "Mailing Address",
    "shared_address": "Shared Address",
    "matched_address": "Matched USPS Address",
    "land_use": "Land Use",
    "mailing_land_use": "Mailing Land Use",
    "homestead": "Homestead",
    "owner_name": "Property Owner",
    "property_owner": "Property Owner",
    "person_name": "Operator / Official",
    "administrator_name": "MDH Administrator",
    "risk_score": "Risk Score",
    "mdh_locations": "MDH Locations",
    "nppes_npis": "NPPES NPIs",
    "residential_mail_flag": "Residential Mail Flag",
    "unlicensed_cluster_flag": "Unlicensed Cluster Flag",
    "oig_mn_name_flag": "MN OIG Match Flag",
    "oig_excl_code": "OIG Exclusion Code",
    "mdh_facilities": "MDH Facilities",
    "nppes_entities": "NPPES Entities",
    "org_count": "Org NPIs at Address",
    "distinct_officials": "Distinct Officials",
    "distinct_locations": "Distinct Locations",
    "total_licenses": "Total MDH Licenses",
    "license_types": "License Types",
    "match_source": "Match Source",
    "link_type": "Link Type",
    "active_entity": "Active Entity",
    "active_official": "Active Official",
    "active_id": "NPI / HFID",
    "excluded_party": "OIG Excluded Party",
    "excluded_specialty": "Excluded Specialty",
    "local_name": "Local Name",
    "local_entity": "Local Entity / Address",
    "local_city": "Local City",
    "oig_name": "OIG Excluded Name",
    "oig_mid_name": "OIG Middle Name",
    "oig_address": "OIG Address",
    "oig_state": "OIG State",
    "oig_dob": "OIG DOB",
    "oig_specialty": "OIG Specialty",
    "excl_type": "Exclusion Authority",
    "excl_date": "Exclusion Date",
    "npi": "NPI",
    "provider_name": "Provider Name",
    "hcpcs_code": "HCPCS Code",
    "hcpcs_desc": "Procedure Description",
    "tot_benes": "Beneficiaries",
    "tot_srvcs": "Total Services",
    "srvcs_per_bene": "Services / Patient",
    "peer_avg_per_bene": "Peer Avg / Patient",
    "peer_multiplier": "Peer Multiplier (x)",
    "est_medicare_payout": "Est. Medicare Payout ($)",
    "total_em_visits": "Total E&M Visits",
    "level5_visits": "Level 5 (99215) Visits",
    "pct_level5": "Level 5 Share (%)",
    "total_em_payout": "Total E&M Payout ($)",
    "recipient_uei": "Recipient UEI",
    "recipient_name": "Recipient Name",
    "recipient_city": "City",
    "recipient_addr": "Street Address",
    "award_count": "Awards",
    "total_hhs_funding": "Total HHS Funding ($)",
    "mdh_hfid": "MDH HFID",
    "mdh_license_type": "MDH License Type",
    "matched_npi": "Matched NPI",
    "nppes_taxonomy": "NPPES Taxonomy",
    "sanctioned_entity": "Sanctioned Entity / Person",
    "action_detail": "Enforcement Code / Status",
    "action_date": "Sanction Date",
    "new_npi": "New NPI",
    "new_entity": "New Entity Name",
    "new_official": "New Authorized Official",
    "new_npi_date": "New NPI Date",
    "days_after_sanction": "Days After Sanction",
    "funding_source": "Funding Source",
    "total_funding_usd": "Est. Funding ($)",
    "active_flags": "Triggered Red Flags"
}

def prettify(df: pd.DataFrame) -> pd.DataFrame:
    renamed = {
        col: DISPLAY_LABELS.get(col, col.replace("_", " ").title())
        for col in df.columns
    }
    return df.rename(columns=renamed)

def add_verification_links(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in ("NPI", "Matched NPI", "NPI / HFID", "New NPI"):
        if col in out.columns:
            out["NPPES Profile"] = out[col].apply(
                lambda x: urllib.parse.urlunparse(
                    ("https", "npiregistry.cms.hhs.gov", f"/provider-view/{str(x).strip()}", "", "", "")
                )
                if pd.notna(x) and str(x).strip().isdigit() and len(str(x).strip()) == 10 else ""
            )
            break
    if "License Id" in out.columns:
        out["DHS Record"] = out["License Id"].apply(
            lambda x: urllib.parse.urlunparse(
                ("https", "licensinglookup.dhs.state.mn.us", "/Details.aspx", "", f"l={str(x).strip()}", "")
            )
            if pd.notna(x) and str(x).strip().isdigit() else ""
        )
    for name_col in ("Active Entity", "Local Entity / Address", "Practice Address", "Operator / Official", "Program Name", "New Entity Name"):
        if name_col in out.columns:
            out["Quick Search"] = out[name_col].apply(
                lambda x: urllib.parse.urlunparse(
                    ("https", "google.com", "/search", "", f"q={urllib.parse.quote(str(x).split('|')[0].strip() + ' Minnesota')}", "")
                )
                if pd.notna(x) and str(x).strip() else ""
            )
            break
    return out

LINK_CONFIG = {
    "NPPES Profile": st.column_config.LinkColumn("NPPES Registry", display_text="View NPI ↗"),
    "DHS Record": st.column_config.LinkColumn("MN DHS License", display_text="View DHS ↗"),
    "Quick Search": st.column_config.LinkColumn("Public Search", display_text="Search MN ↗"),
}

def fetch_dossier_records(db_path: str, query: str) -> dict:
    q = f"%{query.strip().upper()}%"
    conn = sqlite3.connect(db_path)
    results = {}

    queries = {
        "NPPES Providers": """
            SELECT npi, legal_business_name, enumeration_date,
                   TRIM(auth_official_first || ' ' || auth_official_last) AS official_name,
                   norm_practice_addr, norm_mailing_addr, taxonomy_desc_1
            FROM nppes_providers
            WHERE UPPER(npi) LIKE ? OR UPPER(legal_business_name) LIKE ?
               OR UPPER(auth_official_first || ' ' || auth_official_last) LIKE ?
               OR UPPER(norm_practice_addr) LIKE ? OR UPPER(norm_mailing_addr) LIKE ?
        """,
        "MDH Licenses": """
            SELECT hfid, facility_name, license_type, administrator_name,
                   norm_physical_addr, norm_mailing_addr, physical_city
            FROM mdh_licenses
            WHERE UPPER(hfid) LIKE ? OR UPPER(facility_name) LIKE ?
               OR UPPER(administrator_name) LIKE ?
               OR UPPER(norm_physical_addr) LIKE ? OR UPPER(norm_mailing_addr) LIKE ?
        """,
        "DHS Licenses": """
            SELECT license_id, program_name, license_holder, license_type,
                   license_status, norm_addr, city, county
            FROM dhs_licenses
            WHERE UPPER(license_id) LIKE ? OR UPPER(program_name) LIKE ?
               OR UPPER(license_holder) LIKE ? OR UPPER(norm_addr) LIKE ?
        """,
        "OIG Exclusions": """
            SELECT COALESCE(NULLIF(full_person_name, ''), bus_name) AS excluded_party,
                   mid_name, specialty, excl_type, excl_date, address, city, state, zip5
            FROM oig_exclusions
            WHERE UPPER(npi) LIKE ? OR UPPER(full_person_name) LIKE ?
               OR UPPER(bus_name) LIKE ? OR UPPER(norm_address) LIKE ? OR UPPER(address) LIKE ?
        """,
        "MetroGIS Parcels": """
            SELECT norm_addr, matched_address, use_class_1 AS land_use,
                   homestead, owner_name, latitude, longitude
            FROM parcel_enrichment
            WHERE UPPER(norm_addr) LIKE ? OR UPPER(matched_address) LIKE ? OR UPPER(owner_name) LIKE ?
        """,
        "CMS Medicare Billing": """
            SELECT npi, provider_last_org_name, provider_type, hcpcs_code,
                   hcpcs_desc, tot_benes, tot_srvcs,
                   ROUND(tot_srvcs * avg_medicare_payment, 2) AS est_medicare_payout
            FROM cms_medicare_billing
            WHERE UPPER(npi) LIKE ? OR UPPER(provider_last_org_name) LIKE ?
            ORDER BY est_medicare_payout DESC
        """,
        "HHS Grants (USAspending)": """
            SELECT *
            FROM hhs_awards
            WHERE UPPER(recipient_name) LIKE ? OR UPPER(recipient_addr) LIKE ?
        """
    }

    param_counts = {
        "NPPES Providers": 5,
        "MDH Licenses": 5,
        "DHS Licenses": 4,
        "OIG Exclusions": 5,
        "MetroGIS Parcels": 3,
        "CMS Medicare Billing": 2,
        "HHS Grants (USAspending)": 2,
    }

    for section, sql in queries.items():
        params = tuple([q] * sql.count("?"))
        results[section] = pd.read_sql_query(sql, conn, params=params)

    conn.close()
    return results

def build_case_brief_markdown(query: str, dossier: dict) -> str:
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        f"# Public-Record Cross-Registry Dossier: `{query.strip()}`",
        f"**Generated:** {timestamp} | **Source:** MN Healthcare Integrity Pipeline (Public Data Only)",
        "",
        "> **Disclaimer:** This dossier summarizes cross-registry matches from public federal and state datasets for compliance triage and verification. Matches do not constitute proof of wrongdoing.",
        ""
    ]
    for section, df in dossier.items():
        lines.append(f"## {section} ({len(df)} record{'s' if len(df) != 1 else ''})")
        if df.empty:
            lines.append("_No matching records found._\n")
        else:
            df_clean = df.astype(str).apply(lambda s: s.str.replace("|", ", ", regex=False))
            lines.append(df_clean.to_markdown(index=False))
            lines.append("")

    return "\n".join(lines)
