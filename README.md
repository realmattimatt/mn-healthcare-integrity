# mn-healthcare-integrity

An end-to-end Python, SQLite, and Streamlit data engineering pipeline that integrates federal healthcare reimbursement datasets, exclusion registries, and county parcel GIS layers with Minnesota provider directories to surface statistical anomalies and entity discrepancies.

## Key Capabilities

* **Multi-Source ETL Ingestion:** Automated API and streaming CSV loaders for federal grants (`USAspending`), organizational provider registries (`NPPES`), Medicare utilization (`CMS Part B`), state facility licenses (`MDH`), and federal exclusion lists (`HHS OIG LEIE`).
* **Spatial & Land-Use Enrichment:** Geocodes flagged addresses via the U.S. Census Geocoder and queries the Twin Cities **MetroGIS 7-County Regional Parcel** ArcGIS service to classify parcels (`Residential` vs. `Commercial`), property owners, and homestead status.
* **SQL Anomaly & Triage Views:** Seven relational SQLite views using Common Table Expressions (CTEs) and normalized join keys to detect:
  * Organizational NPI clusters operating at residential or unlicensed addresses (`v_unlicensed_clusters`)
  * Multi-location MDH operators sharing a single residential mailing address (`v_mdh_shared_agents`)
  * Medicare Level-5 (`99215`) E&M upcoding skews adjusted by specialty (`v_medicare_upcoding`)
  * Federal HHS grant recipients lacking state facility licensure (`v_grant_licensure_gaps`)
  * Cross-registry matches against active federal OIG exclusions (`v_oig_exclusion_matches`)
  * Unified multi-signal operator risk scoring (`v_entity_scorecard`)
* **Interactive Streamlit Explorer (`app.py`):** Local web dashboard with interactive filters, geospatial map visualization, CSV report exports, and an embedded [Acronyms & Code Cheat Sheet](docs/CODE_CHEATSHEET.md).

## Project Structure

```text
mn-healthcare-integrity/
├── app.py                      # Interactive Streamlit dashboard & map explorer
├── normalize.py                # Business name & USPS street address standardization
├── etl_usaspending.py          # USAspending.gov API client for MN HHS awards
├── etl_nppes.py                # NPPES NPI Registry API loader (MN organizations)
├── etl_cms.py                  # Data.CMS.gov Medicare Part B utilization loader
├── etl_mdh.py                  # Minnesota Dept. of Health facility license loader
├── etl_oig.py                  # HHS OIG LEIE federal exclusion database loader
├── enrich_parcels.py           # Census Geocoder + MetroGIS parcel land-use enrichment
├── export_report.py            # Registers SQL views and exports CSV reports
├── sql/
│   └── views_and_queries.sql   # All 7 analytical SQL views & risk scorecard
├── docs/
│   └── CODE_CHEATSHEET.md      # Reference guide for OIG codes, CPT codes & acronyms
├── data/                       # Local SQLite DB, raw CSVs & exported reports (gitignored)
├── requirements.txt
└── README.md
```

## Quick Start

1. **Clone the repository and install dependencies:**
   ```bash
   git clone https://github.com
   cd mn-healthcare-integrity
   pip install -r requirements.txt
   ```

2. **Run the ETL & enrichment scripts** (place downloaded MDH county CSVs and `oig_leie.csv` in `data/raw/`):
   ```bash
   python etl_usaspending.py
   python etl_nppes.py
   python etl_cms.py
   python etl_mdh.py
   python etl_oig.py
   python enrich_parcels.py
   ```

3. **Build the SQL views, export CSV reports, and launch the dashboard:**
   ```bash
   python export_report.py
   streamlit run app.py
   ```

## Disclaimer

This project identifies statistical outliers, address clustering, and cross-registry discrepancies in public datasets for exploratory data analysis. Flagged records do not constitute proof of billing errors, fraud, or unlawful activity. All datasets used are public, de-identified entity or aggregate records; no Protected Health Information (PHI) is collected or processed.

## License

MIT
