mn-healthcare-integrity

A Python and SQLite data pipeline that cross-references public federal healthcare payment data (CMS Medicare, NPPES, USAspending) with Minnesota state provider and business registries to flag statistical outliers and entity discrepancies.

Goals

• Address & Corporate Clustering: Find physical locations housing multiple organizational NPIs and check Minnesota Secretary of State (MN SOS) filings for shared registered agents or rapid entity formation.
• Medicare Utilization Outliers: Compare Minnesota providers against state specialty baselines per HCPCS procedure code using SQL CTEs to spot volume or services-per-beneficiary anomalies.
• Grant & Licensure Gaps: Match federal HHS grant recipients in Minnesota (USAspending.gov) against Minnesota Department of Health (MDH) licensure records.

Data Sources

• NPPES NPI Registry (CMS): Provider business names, DBAs, authorized officials, and practice/mailing addresses.
• CMS Medicare Physician & Other Practitioners: Procedure volumes, beneficiary counts, submitted charges, and Medicare payments by NPI.
• USAspending.gov API: Federal HHS grants and awards in Minnesota.
• Minnesota Department of Health (MDH): Active state facility and provider licenses.
• Minnesota Secretary of State (MN SOS): Business entity status, filing dates, and registered agents.

Tech Stack

• Python 3 (ETL scripts, API ingestion, text/address normalization)
• SQLite (relational storage, indexing, CTE-based anomaly queries)

Disclaimer

This project surfaces statistical outliers and cross-registry mismatches in public datasets for exploratory analysis. Flagged records are not proof of billing errors, fraud, or unlawful conduct. No Protected Health Information (PHI) is collected or used.

License

MIT
