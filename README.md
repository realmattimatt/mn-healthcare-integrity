# mn-healthcare-integrity

An end-to-end Python, SQLite, and Streamlit data engineering pipeline that integrates federal healthcare reimbursement datasets, exclusion registries, and county parcel GIS layers with Minnesota provider directories to surface statistical anomalies and entity discrepancies.

## Key Capabilities

* **Multi-Source ETL Ingestion:** Automated API and streaming CSV loaders for federal grants (`USAspending`), organizational provider registries (`NPPES`), Medicare utilization (`CMS Part B`), state facility licenses (`MDH` & `DHS`), and federal exclusion lists (`HHS OIG LEIE`).
* **Spatial & Land-Use Enrichment:** Geocodes flagged addresses via the U.S. Census Geocoder and queries the Twin Cities **MetroGIS 7-County Regional Parcel** ArcGIS service to classify parcels (`Residential` vs. `Commercial`), property owners, and homestead status.
* **SQL Anomaly & Triage Views:** Eleven relational SQLite views using Common Table Expressions (CTEs) and normalized join keys to detect:
  * Organizational NPI clusters operating at residential or unlicensed addresses (`v_unlicensed_clusters`)
  * Multi-location MDH operators sharing a single residential mailing address (`v_mdh_shared_agents`)
  * Medicare Level-5 (`99215`) E&M upcoding skews and high-volume outliers adjusted by specialty (`v_medicare_upcoding`, `v_medicare_volume_outliers`)
  * Federal HHS grant recipients lacking state facility licensure (`v_grant_licensure_gaps`)
  * Cross-registry matches and shared street addresses against active federal OIG exclusions (`v_oig_exclusion_matches`, `v_oig_address_links`)
  * Revoked, suspended, or conditional DHS licenses linked to active NPIs and rapid post-sanction openings (`v_dhs_enforcement_links`, `v_phoenix_entities`)
  * Unified multi-signal operator risk scoring (`v_entity_scorecard`)
* **Interactive Streamlit Explorer (`app.py`):** Local 12-tab web dashboard with interactive filters, a `pydeck` geospatial map with hover tooltips, one-click external verification links, CSV report exports, an embedded [Acronyms & Code Cheat Sheet](docs/CODE_CHEATSHEET.md), and a step-by-step [Investigation & Verification Workflow](docs/INVESTIGATION_WORKFLOW.md).

## Project Structure

```text
mn-healthcare-integrity/
├── app.py                        # 12-tab interactive Streamlit explorer & pydeck map
├── ui_helpers.py                 # Display column formatting & one-click verification links
├── normalize.py                  # Standardized USPS address & entity name normalization
├── etl_usaspending.py            # Federal HHS grant & contract awards ingestion
├── etl_nppes.py                  # CMS NPPES organizational NPI registry ingestion
├── etl_cms.py                    # CMS Medicare Part B utilization & payment ingestion
├── etl_mdh.py                    # Minnesota Dept. of Health (MDH) licensing ingestion
├── etl_dhs.py                    # Minnesota Dept. of Human Services (DHS) licensing ingestion
├── etl_oig.py                    # Federal HHS-OIG LEIE exclusion list ingestion
├── enrich_parcels.py             # U.S. Census geocoding & MetroGIS county parcel enrichment
├── export_report.py              # Builds all 11 SQL views & exports CSV audit reports
├── requirements.txt              # Python package dependencies
├── docs/
│   ├── CODE_CHEATSHEET.md        # Reference guide for OIG authorities, CPT codes & flags
│   └── INVESTIGATION_WORKFLOW.md # Step-by-step public-record verification & triage playbook
├── images/
│   ├── entity_risk_scorecard.png # Risk scorecard preview
│   ├── flagged_parcel_map.png    # Geospatial parcel map preview
│   └── phoenix_entities.png      # Post-sanction entity detection preview
├── sql/
│   └── views_and_queries.sql     # 11 analytical SQL views & cross-registry entity resolution
└── data/                         # Local data directory (gitignored)
    ├── raw/                      # Downloaded MDH, DHS & OIG LEIE source CSVs
    ├── reports/                  # Exported CSV audit reports from export_report.py
    └── mn_integrity.db           # Generated SQLite database
```

## Quick Start

1. **Clone the repository and install dependencies:**
   ```bash
   git clone https://github.com
   cd mn-healthcare-integrity
   pip install -r requirements.txt
   ```

2. **Run the ETL & enrichment scripts** (place downloaded MDH/DHS county CSVs and `oig_leie.csv` in `data/raw/`):
   ```bash
   python etl_usaspending.py
   python etl_nppes.py
   python etl_cms.py
   python etl_mdh.py
   python etl_dhs.py
   python etl_oig.py
   python enrich_parcels.py
   ```

3. **Build the SQL views, export CSV reports, and launch the dashboard:**
   ```bash
   python export_report.py
   streamlit run app.py
   ```

## Screen Views

* **Entity Risk Scorecard:** ![Entity Risk Scorecard](images/entity_risk_scorecard.png)
* **Flagged Parcel Map:** ![Flagged Parcel Map](images/flagged_parcel_map.png)
* **Phoenix Entities:** ![Phoenix Entities](images/phoenix_entities.png)

## Disclaimer

This project identifies statistical outliers, address clustering, and cross-registry discrepancies in public datasets for exploratory data analysis. Flagged records do not constitute proof of billing errors, fraud, or unlawful activity. All datasets used are public, de-identified entity or aggregate records; no Protected Health Information (PHI) is collected or processed.

## Author

**Matt** — Data & Healthcare Compliance Analytics  
* **GitHub:** [@realmattimatt](https://github.com)
* **Location:** Minnesota, USA
* **Email:** projectsmmatti@gmail.com

## License

MIT

