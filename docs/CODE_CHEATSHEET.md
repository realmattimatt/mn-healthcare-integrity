# Healthcare Integrity Acronyms & Code Cheat Sheet

## 1. Core Agencies & Identifiers

| Acronym | Full Name | What It Does in This Pipeline |
| :--- | :--- | :--- |
| **HHS** | U.S. Department of Health and Human Services | Federal parent agency overseeing CMS, OIG, HRSA, SAMHSA, and ACF. |
| **CMS** | Centers for Medicare & Medicaid Services | Administers federal Medicare and oversees state Medicaid programs. |
| **NPPES** | National Plan and Provider Enumeration System | Federal CMS registry that issues and tracks 10-digit NPIs. |
| **NPI** | National Provider Identifier | Unique 10-digit ID (`NPI-1` = Individual clinician; `NPI-2` = Organization/LLC/Facility). |
| **UEI** | Unique Entity Identifier | 12-character alphanumeric ID used by SAM.gov and USAspending.gov to track grant recipients. |
| **MDH** | Minnesota Department of Health | Licenses hospitals, assisted living facilities, home care agencies, and nursing homes. |
| **HFID** | Health Facility Identification Number | Unique state facility ID assigned by MDH. |
| **DHS** | Minnesota Department of Human Services | Administers Minnesota Medicaid (MHCP) and 245D waiver/group-home licensing. |
| **OIG / LEIE** | Office of Inspector General / List of Excluded Individuals and Entities | Federal database of people and businesses barred from Medicare and Medicaid. |
| **MetroGIS** | Twin Cities Metropolitan Council Regional Parcels | County property tax GIS layer used to check if an address is `Residential` or `Commercial`. |

---

## 2. OIG Exclusion Authority Codes (`excl_type`)

When a person or business matches in `v_oig_exclusion_matches`, `excl_type` explains **why** they were excluded under Section 1128 of the Social Security Act.

### Mandatory Exclusions (`1128a` — Minimum 5-Year Ban)

| Code | Meaning | Plain-English Translation |
| :--- | :--- | :--- |
| **`1128a1`** | Program-related crimes | Convicted of Medicare or Medicaid fraud, kickbacks, or false billing. |
| **`1128a2`** | Patient abuse or neglect | Convicted of abusing or neglecting a patient or resident. |
| **`1128a3`** | Felony healthcare fraud | Felony fraud involving private insurance or non-Medicare/Medicaid health programs. |
| **`1128a4`** | Felony controlled substance | Felony conviction involving prescription drugs or controlled substances. |

### Permissive Exclusions (`1128b` — Discretionary Ban)

| Code | Meaning | Plain-English Translation |
| :--- | :--- | :--- |
| **`1128b1`** | Misdemeanor healthcare fraud | Misdemeanor conviction related to healthcare fraud or billing. |
| **`1128b4`** | License revocation or suspension | State nursing, medical, or pharmacy board revoked or suspended their license. |
| **`1128b5`** | Exclusion under another program | Suspended or barred by another federal or state healthcare program. |
| **`1128b7`** | Fraud, kickbacks & prohibited acts | Administrative/civil finding of false claims or illegal kickbacks. |
| **`1128b8`** | Entities controlled by sanctioned person | An excluded individual owns 5%+ or acts as an officer/managing employee. |
| **`1128b14`** | Default on HEAL loans | Defaulted on federal Health Education Assistance Loans. |

---

## 3. Common Medicare Billing Codes (`HCPCS` / `CPT`)

| Code | Procedure Description | What to Look For |
| :--- | :--- | :--- |
| **`99211`–`99214`** | Established Patient Office Visits (Levels 1–4) | Routine to moderately complex clinic visits (make up the majority of normal primary care). |
| **`99215`** | Established Patient Office Visit (Level 5) | Highest-complexity clinic visit; 75%–100% share in primary care signals potential **upcoding**. |
| **`99231`–`99233`** | Subsequent Hospital Inpatient Care | Daily hospital rounding visits (`99233` is the highest-complexity tier). |
| **`97110`** | Therapeutic Exercises | Physical/occupational therapy; multiple visits per patient per week is normally expected. |
| **`97530`** | Therapeutic Activities | One-on-one functional therapy sessions. |
| **`G0438` / `G0439`** | Annual Wellness Visits | Initial (`G0438`) and subsequent (`G0439`) Medicare preventive checkups. |

---

## 4. Property & Parcel Terms (`parcel_enrichment`)

| Term | Values | What It Tells You |
| :--- | :--- | :--- |
| **Land Use (`use_class_1`)** | `Residential` vs. `Commercial` | Separates private single-family homes/townhomes from commercial medical office suites. |
| **Homestead** | `Yes` vs. `No` | `Yes` = Owner claims the house as their primary home; `No` = Rental, investor-owned, or commercial. |