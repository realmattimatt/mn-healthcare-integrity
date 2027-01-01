import urllib.parse
import pandas as pd
import streamlit as st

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
    "days_after_sanction": "Days After Sanction"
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
