import os
import sqlite3
import pandas as pd
import streamlit as st
import pydeck as pdk
from ui_helpers import (
    prettify,
    add_verification_links,
    LINK_CONFIG,
    fetch_dossier_records,
    build_case_brief_markdown,
)

DB_PATH = os.path.join("data", "mn_integrity.db")
CHEATSHEET_PATH = os.path.join("docs", "CODE_CHEATSHEET.md")

st.set_page_config(
    page_title="MN Healthcare Integrity Pipeline",
    page_icon="🔍",
    layout="wide"
)

@st.cache_data(ttl=60)
def load_query(sql: str) -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query(sql, conn)
    conn.close()
    return df

def load_table_counts() -> dict:
    conn = sqlite3.connect(DB_PATH)
    tables = [
        "hhs_awards",
        "nppes_providers",
        "cms_medicare_billing",
        "mdh_licenses",
        "dhs_licenses",
        "oig_exclusions",
        "parcel_enrichment"
    ]
    
    counts = {}
    for t in tables:
        try:
            counts[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        except sqlite3.OperationalError:
            counts[t] = 0
    conn.close()
    return counts

st.title("🔍 Minnesota Healthcare Integrity & Anomaly Explorer")
st.caption("Cross-referencing CMS Medicare, NPPES, USAspending, MDH Licenses, MetroGIS Parcels & OIG Exclusions")

if not os.path.exists(DB_PATH):
    st.error(f"Database not found at {DB_PATH}. Run your ETL scripts first.")
    st.stop()

counts = load_table_counts()
c1, c2, c3, c4, c5, c6, c7 = st.columns(7)
c1.metric("HHS Awards", f"{counts['hhs_awards']:,}")
c2.metric("NPPES Orgs", f"{counts['nppes_providers']:,}")
c3.metric("CMS Billing Rows", f"{counts['cms_medicare_billing']:,}")
c4.metric("MDH Licenses", f"{counts['mdh_licenses']:,}")
c5.metric("DHS Licenses", f"{counts['dhs_licenses']:,}")
c6.metric("Parcels Enriched", f"{counts['parcel_enrichment']:,}")
c7.metric("OIG Exclusions", f"{counts['oig_exclusions']:,}")

st.divider()

PAGES = [
    "🎯 Entity Risk Scorecard",
    "💵 Funded Compliance Risks",
    "🔎 Entity & Address Dossier",
    "🗺️ Flagged Parcel Map",
    "🔥 Phoenix Entities",
    "⚖️ DHS Enforcement Links",
    "🔗 OIG Address Links",
    "🚫 OIG Exclusion Matches",
    "🏠 Unlicensed Address Clusters",
    "📬 Shared MDH Mailing/Agents",
    "📈 Medicare 99215 Upcoding",
    "📊 Medicare Volume Outliers",
    "💰 HHS Grant vs. License Gaps",
    "📖 Codes & Acronyms Cheat Sheet",
]

with st.sidebar:
    st.header("Navigation")
    selected_page = st.radio("Select View", PAGES, label_visibility="collapsed")


# Tab 0: Unified Risk Scorecard
if selected_page == "🎯 Entity Risk Scorecard":
    st.subheader("Multi-Signal Operator & Entity Risk Scorecard")
    st.markdown("Ranks individuals appearing across multiple red-flag layers (multiple MDH locations, multiple NPPES NPIs, residential mailing addresses, unlicensed clusters, or MN OIG name matches).")
    df_score = load_query("SELECT * FROM v_entity_scorecard")

    signal_count = (
        (df_score["mdh_locations"] >= 3).astype(int)
        + (df_score["nppes_npis"] >= 2).astype(int)
        + (df_score["residential_mail_flag"] == 1).astype(int)
        + (df_score["unlicensed_cluster_flag"] == 1).astype(int)
        + (df_score["oig_mn_name_flag"] == 1).astype(int)
    )

    col_a, col_b, col_c = st.columns([1, 1, 2])
    min_score = col_a.slider("Minimum Risk Score", 3, 12, 4)
    multi_only = col_b.checkbox("Require 2+ Overlapping Signals", value=True)
    search_person = col_c.text_input("Search Person or Business Name", key="score_search")

    mask = df_score["risk_score"] >= min_score
    if multi_only:
        mask = mask & (signal_count >= 2)
    filtered = df_score[mask]

    if search_person:
        text_mask = filtered.astype(str).apply(lambda x: x.str.contains(search_person, case=False, na=False)).any(axis=1)
        filtered = filtered[text_mask]

    st.caption(f"Showing {len(filtered)} of {len(df_score)} flagged operators")
    st.dataframe(add_verification_links(prettify(filtered)), width="stretch", hide_index=True, column_config=LINK_CONFIG)

# Funded Compliance Risks
if selected_page == "💵 Funded Compliance Risks":
    st.subheader("Funded Compliance Risks: Entities Receiving Medicare or HHS Dollars Alongside Red Flags")
    st.markdown("Filters out $0 directory listings so you can prioritize entities actively receiving federal Medicare Part B or HHS grant payouts while triggering structural or exclusion flags.")
    df_funded = load_query("SELECT * FROM mat_funded_compliance_risks")

    col_f1, col_f2, col_f3 = st.columns([1, 1, 2])
    source_filter = col_f1.selectbox("Funding Source", ["All", "MEDICARE_PART_B", "HHS_FEDERAL_GRANT"])
    min_dollars = col_f2.number_input("Min Funding ($)", min_value=0, value=10000, step=10000)
    search_funded = col_f3.text_input("Search Entity, Official, Address, or Flag", key="funded_search")

    filtered_funded = df_funded[df_funded["total_funding_usd"] >= min_dollars]
    if source_filter != "All":
        filtered_funded = filtered_funded[filtered_funded["funding_source"] == source_filter]
    if search_funded:
        mask = filtered_funded.astype(str).apply(lambda x: x.str.contains(search_funded, case=False, na=False)).any(axis=1)
        filtered_funded = filtered_funded[mask]

    total_exposed = filtered_funded["total_funding_usd"].sum()
    st.caption(f"Showing {len(filtered_funded)} of {len(df_funded)} funded flagged entities | Combined Filtered Volume: **${total_exposed:,.2f}**")
    st.dataframe(add_verification_links(prettify(filtered_funded)), width="stretch", hide_index=True, column_config=LINK_CONFIG)


# Tab 1: Interactive Geospatial Map of Flagged Parcels
if selected_page == "🗺️ Flagged Parcel Map":
    st.subheader("Geospatial View of Flagged Cluster & Shared Mailing Addresses")
    df_map = load_query("""
        SELECT 
            norm_addr,
            matched_address,
            latitude,
            longitude,
            use_class_1 AS land_use,
            homestead,
            owner_name
        FROM parcel_enrichment
        WHERE latitude IS NOT NULL AND longitude IS NOT NULL
    """)
    if df_map.empty:
        st.info("No geocoded coordinates found in parcel_enrichment yet.")
    else:
        col_m1, col_m2 = st.columns([1, 2])
        land_filter = col_m1.radio(
            "Filter by Parcel Land Use",
            ["All Flagged Parcels", "Residential Only", "Commercial Only"],
            horizontal=False
        )
        owner_search = col_m2.text_input("Search Address or Property Owner on Map", key="map_search")

        if land_filter == "Residential Only":
            df_map = df_map[df_map["land_use"].str.contains("RESIDENTIAL", case=False, na=False)]
        elif land_filter == "Commercial Only":
            df_map = df_map[df_map["land_use"].str.contains("COMMERCIAL", case=False, na=False)]

        if owner_search:
            mask = df_map.astype(str).apply(lambda x: x.str.contains(owner_search, case=False, na=False)).any(axis=1)
            df_map = df_map[mask]

        # RGB colors for pydeck: Red for Residential, Blue for Commercial/Other
        df_map = df_map.fillna("")

        df_map["color"] = df_map["land_use"].apply(
            lambda u: [255, 75, 75, 210] if "RESIDENTIAL" in str(u).upper() else [31, 119, 180, 210]
        )

        st.caption(f"Showing {len(df_map)} geocoded parcels — hover over any dot for owner & land-use details (🔴 Residential | 🔵 Commercial / Other)")

        layer = pdk.Layer(
            "ScatterplotLayer",
            data=df_map,
            get_position=["longitude", "latitude"],
            get_fill_color="color",
            get_radius=180,
            radius_min_pixels=6,
            radius_max_pixels=15,
            pickable=True,
            auto_highlight=True
        )

        view_state = pdk.ViewState(latitude=45.05, longitude=-93.28, zoom=9.5, pitch=0)

        tooltip = {
            "html": (
                "<b>Address:</b> {matched_address}<br/>"
                "<b>Land Use:</b> {land_use}<br/>"
                "<b>Property Owner:</b> {owner_name}<br/>"
                "<b>Homestead:</b> {homestead}"
            ),
            "style": {
                "backgroundColor": "#1E1E1E",
                "color": "white",
                "fontSize": "13px",
                "padding": "10px",
                "borderRadius": "6px"
            }
        }

        st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view_state, tooltip=tooltip))


        st.dataframe(
            prettify(df_map[["norm_addr", "land_use", "homestead", "owner_name", "matched_address"]]),
            width="stretch",
            hide_index=True
        )

# Tab 2: Unlicensed Address Clusters
if selected_page == "🏠 Unlicensed Address Clusters":
    st.subheader("Organizational NPI Clusters Lacking Both MDH and DHS Licenses")
    df_clust = load_query("SELECT * FROM v_unlicensed_clusters")
    res_only_1 = st.checkbox("Show Residential Parcels Only", key="res1")
    if res_only_1:
        df_clust = df_clust[df_clust["land_use"].str.contains("RESIDENTIAL", case=False, na=False)]
    st.dataframe(prettify(df_clust), width="stretch", hide_index=True)

# Tab 3: Shared MDH Mailing/Agents
if selected_page == "📬 Shared MDH Mailing/Agents":
    st.subheader("Multi-Location MDH Operators Sharing One Mailing Address & Administrator")
    df_mdh = load_query("SELECT * FROM v_mdh_shared_agents")
    col1, col2 = st.columns([1, 2])
    res_only_2 = col1.checkbox("Show Residential Mailing Addresses Only", key="res2")
    search_mdh = col2.text_input("Filter by Administrator, Facility, or City", key="mdh_search")
    if res_only_2:
        df_mdh = df_mdh[df_mdh["mailing_land_use"].str.contains("RESIDENTIAL", case=False, na=False)]
    if search_mdh:
        mask = df_mdh.astype(str).apply(lambda x: x.str.contains(search_mdh, case=False, na=False)).any(axis=1)
        df_mdh = df_mdh[mask]
    st.caption(f"Showing {len(df_mdh)} operator groups")
    st.dataframe(prettify(df_mdh), width="stretch", hide_index=True)


# Tab 4: OIG Exclusion Matches
if selected_page == "🚫 OIG Exclusion Matches":
    st.subheader("Potential Matches Against Federal OIG Exclusion List (LEIE)")
    df_oig = load_query("SELECT * FROM v_oig_exclusion_matches")
    col1, col2 = st.columns([1, 2])
    mn_only = col1.checkbox("Show Minnesota (MN) OIG Records Only", value=True)
    search_oig = col2.text_input("Search Name, Entity, or Exclusion Code (e.g., 1128a1)", key="oig_search")
    if mn_only:
        df_oig = df_oig[df_oig["oig_state"] == "MN"]
    if search_oig:
        mask = df_oig.astype(str).apply(lambda x: x.str.contains(search_oig, case=False, na=False)).any(axis=1)
        df_oig = df_oig[mask]
    st.dataframe(
    add_verification_links(prettify(df_oig)),
    width="stretch",
    hide_index=True,
    column_config=LINK_CONFIG
)

# Tab 5: Medicare 99215 Upcoding
if selected_page == "📈 Medicare 99215 Upcoding":
    st.subheader("Medicare Level-5 (99215) E&M Upcoding Skew")
    df_cms = load_query("SELECT * FROM v_medicare_upcoding")
    min_pct = st.slider("Minimum 99215 Share (%)", 40, 100, 50)
    st.dataframe(
        prettify(df_cms[df_cms["pct_level5"] >= min_pct]),
        width="stretch",
        hide_index=True,
        column_config={
            "Total E&M Payout ($)": st.column_config.NumberColumn(format="dollar"),
            "Level 5 Share (%)": st.column_config.NumberColumn(format="%.1f%%")
        }
    )

# Tab 6: HHS Grant vs License Gaps
if selected_page == "💰 HHS Grant vs. License Gaps":
    st.subheader("Federal HHS Grant Recipients vs. MDH Licensure & NPPES")
    df_grants = load_query("SELECT * FROM v_grant_licensure_gaps")
    st.dataframe(
        prettify(df_grants),
        width="stretch",
        hide_index=True,
        column_config={
            "Total HHS Funding ($)": st.column_config.NumberColumn(format="dollar")
        }
    )

# Tab 7: Codes & Acronyms Cheat Sheet
if selected_page == "📖 Codes & Acronyms Cheat Sheet":
    if os.path.exists(CHEATSHEET_PATH):
        with open(CHEATSHEET_PATH, "r", encoding="utf-8") as f:
            st.markdown(f.read())
    else:
        st.info("Create docs/CODE_CHEATSHEET.md to display the reference guide here.")

# Tab 8: OIG Address Links
if selected_page == "🔗 OIG Address Links":
    st.subheader("Active Entities Sharing an Exact Street Address with a Minnesota OIG Exclusion")
    df_addr_oig = load_query("SELECT * FROM v_oig_address_links")
    recent_only = st.checkbox("Show Post-2015 Exclusions Only", value=True, key="recent_oig_addr")
    if recent_only:
        df_addr_oig = df_addr_oig[df_addr_oig["excl_date"] >= "20150101"]
    st.caption(f"Showing {len(df_addr_oig)} address-linked records")
    st.dataframe(
    add_verification_links(prettify(df_addr_oig)),
    width="stretch",
    hide_index=True,
    column_config=LINK_CONFIG
)

# Tab 9: Medicare Volume Outliers
if selected_page == "📊 Medicare Volume Outliers":
    st.subheader("Medicare Services-Per-Beneficiary Outliers (3x+ Specialty Peer Average)")
    df_vol = load_query("SELECT * FROM v_medicare_volume_outliers")
    min_mult = st.slider("Minimum Peer Multiplier (x)", 3.0, 15.0, 3.5, step=0.5)
    filtered_vol = df_vol[df_vol["peer_multiplier"] >= min_mult]
    st.caption(f"Showing {len(filtered_vol)} high-volume billing lines")
    st.dataframe(
        prettify(filtered_vol),
        width="stretch",
        hide_index=True,
        column_config={
            "Est. Medicare Payout ($)": st.column_config.NumberColumn(format="dollar"),
            "Peer Multiplier (x)": st.column_config.NumberColumn(format="%.2fx")
        }
    )

# Tab 10: DHS Enforcement Links
if selected_page == "⚖️ DHS Enforcement Links":
    st.subheader("Revoked, Suspended & Conditional DHS Licenses Linked to Active NPIs")
    df_dhs_enf = load_query("SELECT * FROM v_dhs_enforcement_links")
    status_filter = st.radio(
        "Filter by DHS License Status",
        ["All Non-Active", "Revoked / Suspended Only", "Conditional Only"],
        horizontal=True
    )
    if status_filter == "Revoked / Suspended Only":
        df_dhs_enf = df_dhs_enf[df_dhs_enf["license_status"].str.contains("REVOK|SUSPEND", case=False, na=False)]
    elif status_filter == "Conditional Only":
        df_dhs_enf = df_dhs_enf[df_dhs_enf["license_status"].str.contains("CONDITION", case=False, na=False)]
    st.caption(f"Showing {len(df_dhs_enf)} DHS enforcement-linked records")
    st.dataframe(
    add_verification_links(prettify(df_dhs_enf)),
    width="stretch",
    hide_index=True,
    column_config=LINK_CONFIG
)

# Tab 11: Phoenix Entities
if selected_page == "🔥 Phoenix Entities":
    st.subheader("Phoenix Entities: New Org NPIs Opened After DHS Revocation or OIG Exclusion")
    df_phoenix = load_query("SELECT * FROM v_phoenix_entities")
    col_p1, col_p2 = st.columns([1, 2])
    max_days = col_p1.slider("Max Days After Sanction (up to 20 yrs)", 30, 7300, 365, step=30)
    search_phx = col_p2.text_input("Search Address, Sanctioned Party, or New Entity", key="phx_search")

    filtered_phx = df_phoenix[df_phoenix["days_after_sanction"] <= max_days]
    if search_phx:
        mask = filtered_phx.astype(str).apply(lambda x: x.str.contains(search_phx, case=False, na=False)).any(axis=1)
        filtered_phx = filtered_phx[mask]

    st.caption(f"Showing {len(filtered_phx)} of {len(df_phoenix)} post-enforcement NPI registrations")
    st.dataframe(add_verification_links(prettify(filtered_phx)), width="stretch", hide_index=True, column_config=LINK_CONFIG)

# Tab 12: Entity & Address Dossier
if selected_page == "🔎 Entity & Address Dossier":
    st.subheader("Single-View Cross-Registry Entity & Address Dossier")
    st.markdown("Enter a person's name, business name, 10-digit NPI, or street address to pull all matching records across all 7 tables and export a clean case brief.")
    dossier_query = st.text_input(
        "Search Name, Entity, NPI, or Street Address (e.g., Brighthope, Russell, 1588419048, or 5545 154TH)",
        key="dossier_input"
    )

    if dossier_query.strip():
        dossier = fetch_dossier_records(DB_PATH, dossier_query)
        total_hits = sum(len(df) for df in dossier.values())

        col_d1, col_d2 = st.columns([3, 1])
        col_d1.info(f"Found **{total_hits}** total matching records across 7 tables for **`{dossier_query.strip()}`**.")
        brief_md = build_case_brief_markdown(dossier_query, dossier)
        safe_slug = "".join(c if c.isalnum() else "_" for c in dossier_query.strip())[:30]
        col_d2.download_button(
            label="📥 Download Case Brief (.md)",
            data=brief_md,
            file_name=f"dossier_{safe_slug}.md",
            mime="text/markdown",
            use_container_width=True
        )

        for section, df_sec in dossier.items():
            with st.expander(f"{section} ({len(df_sec)})", expanded=not df_sec.empty):
                if df_sec.empty:
                    st.caption("No matching records found in this table.")
                else:
                    st.dataframe(
                        add_verification_links(prettify(df_sec)),
                        width="stretch",
                        hide_index=True,
                        column_config=LINK_CONFIG
                    )
