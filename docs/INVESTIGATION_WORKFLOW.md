# Public-Record Verification & Triage Workflow

> **Important Note:** Automated SQL views and geospatial clustering identify **statistical outliers, address overlap, and cross-registry discrepancies** in public datasets. Flagged records do **not** constitute proof of billing errors, fraud, or unlawful conduct. Always follow the structured verification steps below to rule out benign explanations before documenting or escalating a finding.

---

## Step 1: Triage & Prioritization in the Explorer (`app.py`)

Start with views that combine multiple independent signals rather than single-variable outliers:

1. **Multi-Signal Risk Scorecard (`v_entity_scorecard`):** Filter for operators scoring `4+` across multiple layers (multiple MDH locations, multiple NPPES NPIs, residential mailing addresses, unlicensed clusters, or Minnesota OIG matches).
2. **Phoenix Entities (`v_phoenix_entities`):** Sort by **Days After Sanction** (`<= 365 days` first) to separate rapid post-sanction NPI registrations from multi-decade commercial real estate turnover.
3. **DHS Enforcement Links (`v_dhs_enforcement_links`):** Filter for `Revoked`, `Suspended`, or `Temp Immediate Suspension` statuses still linked to active organizational NPIs.
4. **Unlicensed Address Clusters (`v_unlicensed_clusters`):** Filter for `Residential` parcels lacking both MDH and DHS state licensure.

---

## Step 2: Rule Out Common False Positives

Before researching an entity externally, check for four common benign patterns:

| Pattern | How to Spot It | Why It Happens |
| :--- | :--- | :--- |
| **Commercial Office / Strip-Mall Turnover** | Address includes a suite (`STE`, `UNIT`, `#`) and `Land Use` is `Commercial` (or a neighbor parcel hit within 35m). | Multi-tenant office buildings along major corridors regularly lease vacant suites to new clinics or administrative home-care offices. |
| **Common Name Collisions** | `OIG State` is out-of-state (`NJ`, `FL`, `TX`), or middle initial / DOB does not match. | Common names in Minnesota frequently match unrelated individuals on the national OIG LEIE database. |
| **Stale NPPES Directory Records** | Entity is dissolved on MN Secretary of State and has `$0` in recent CMS/USAspending records. | CMS NPPES records remain marked `Active` indefinitely unless a provider submits a manual deactivation form. |
| **Institutional Health Systems** | Major hospital networks (`Mayo`, `Allina`, `Fairview`, `HealthPartners`, `CentraCare`) registering multiple clinic NPIs at one campus. | Large hospital campuses routinely hold separate organizational NPIs for outpatient surgery, dialysis, pharmacy, and behavioral clinics. |

---

## Step 3: Four-Point External Public-Record Verification

For high-priority leads that pass Step 2, verify the exact identifiers across four authoritative public portals:

### 1. Federal Provider Registry (`CMS NPPES`)
* Click **View NPI ↗** in the dashboard (or search the 10-digit NPI at `npiregistry.cms.hhs.gov`).
* **Verify:** Current NPI status (`Active` vs. `Deactivated`), **Enumeration Date**, **Authorized Official** full name and title (`Owner`, `President`, `Managing Member`), and both **Practice** and **Mailing** street addresses.

### 2. Minnesota Corporate Filings (`MN Secretary of State`)
* Click **MN SOS ↗** in the dashboard (or search by **Business Name**, **Party Name**, or **Address** with *Include Inactive* checked at `mblsportal.sos.state.mn.us/Business/Search`).
* **Verify:**
  * **Business Status:** `Active / In Good Standing` vs. `Inactive / Administratively Terminated`.
  * **Original Filing Date:** Compare directly against the NPPES `Enumeration Date` and any prior OIG/DHS sanction date.
  * **Registered Agent, Manager & Organizers:** Check whether the new LLC shares an organizer, manager, or registered agent with a previously sanctioned entity.

### 3. State Facility & Waiver Licensure (`MDH` & `DHS`)
* Cross-check the entity name, license holder, and street address against:
  * **Minnesota DHS Licensing Information Lookup** (`licensinglookup.dhs.state.mn.us`) for 245D waiver, adult day, mental health, and substance-use licenses (including conditional licenses, fines, and revocations).
  * **MDH Health Care Provider Directory** (`health.state.mn.us/facilities/regulation/directory`) for assisted living, home care, and nursing facilities.

### 4. County Property Tax & Parcel Records (`MetroGIS` / County Assessor)
* Verify `Land Use`, `Homestead` status (`Yes` = owner-occupied primary residence; `No` = rental or investor-owned), and `Property Owner` (`owner_name`) to determine whether a residential address is owned by the operator, a relative, or an unrelated landlord.

---

## Step 4: Public Funding & Claims Footprint Check

* **Medicare Part B (`cms_medicare_billing`):** Query the 10-digit NPI to check total beneficiaries, total services, and estimated Medicare payouts (note: public CMS utilization releases carry an ~18–24 month reporting lag).
* **Federal Grants & Contracts (`USAspending.gov`):** Search the exact legal business name and UEI for federal HHS, HRSA, or SAMHSA awards.
* **Medicaid (`MHCP` / `MMIS`):** Individual provider Medicaid claims are not publicly accessible; only internal state program-integrity investigators can audit MHCP enrollment and MMIS billing history.

---

## Step 5: Objective Documentation & Escalation Channels

When a multi-registry discrepancy is verified as active and involves potential excluded-party control (`42 CFR § 1001.1001` / OIG `1128b8`), post-revocation billing, or severe upcoding outliers, document **only verifiable public identifiers** (NPI, MN SOS File Number, DHS/MDH License ID, OIG Exclusion Date/Code, and exact street address) without alleging criminal intent.

* **Minnesota DHS Office of Inspector General (OIG) — Surveillance and Integrity Review Section (SIRS):** [Minnesota DHS OIG Fraud Hotline](https://mn.gov)
* **Minnesota Attorney General’s Office — Medicaid Fraud Control Unit (MFCU):** [Minnesota AG Medicaid Fraud Control Unit](https://ag.state.mn.us)
* **U.S. HHS Office of Inspector General (HHS-OIG):** [HHS-OIG Report Fraud](https://hhs.gov)
