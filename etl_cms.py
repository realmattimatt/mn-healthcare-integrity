import os
import sqlite3
import time
import requests

DATASET_UUID = "92396110-2aed-4d63-a6a2-5d6207d46a29"
CMS_API = "https://" + "data.cms.gov/data-api/v1/dataset/" + f"{DATASET_UUID}/data"
DB_PATH = os.path.join("data", "mn_integrity.db")

def init_cms_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS cms_medicare_billing (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            npi TEXT,
            provider_last_org_name TEXT,
            provider_first_name TEXT,
            provider_entity_code TEXT,
            provider_type TEXT,
            provider_city TEXT,
            provider_zip5 TEXT,
            hcpcs_code TEXT,
            hcpcs_desc TEXT,
            place_of_service TEXT,
            tot_benes INTEGER,
            tot_srvcs REAL,
            avg_submitted_chrg REAL,
            avg_medicare_allowed REAL,
            avg_medicare_payment REAL,
            UNIQUE(npi, hcpcs_code, place_of_service)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_cms_npi ON cms_medicare_billing(npi)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_cms_type_hcpcs ON cms_medicare_billing(provider_type, hcpcs_code)")
    conn.commit()

def to_float(val):
    try:
        return float(val) if val not in (None, "") else 0.0
    except ValueError:
        return 0.0

def to_int(val):
    try:
        return int(float(val)) if val not in (None, "") else 0
    except ValueError:
        return 0

def pull_mn_medicare(max_rows=10000, batch_size=2000):
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    init_cms_table(conn)

    offset = 0
    total_saved = 0

    while total_saved < max_rows:
        params = {
            "filter[Rndrng_Prvdr_State_Abrvtn]": "MN",
            "size": batch_size,
            "offset": offset
        }
        res = requests.get(CMS_API, params=params, timeout=60)
        res.raise_for_status()
        rows = res.json()

        if not rows:
            break

        batch = []
        for r in rows:
            batch.append((
                str(r.get("Rndrng_NPI") or ""),
                r.get("Rndrng_Prvdr_Last_Org_Name") or "",
                r.get("Rndrng_Prvdr_First_Name") or "",
                r.get("Rndrng_Prvdr_Ent_Cd") or "",
                r.get("Rndrng_Prvdr_Type") or "",
                r.get("Rndrng_Prvdr_City") or "",
                (r.get("Rndrng_Prvdr_Zip5") or "")[:5],
                r.get("HCPCS_Cd") or "",
                r.get("HCPCS_Desc") or "",
                r.get("Place_Of_Srvc") or "",
                to_int(r.get("Tot_Benes")),
                to_float(r.get("Tot_Srvcs")),
                to_float(r.get("Avg_Sbmtd_Chrg")),
                to_float(r.get("Avg_Mdcr_Alowd_Amt")),
                to_float(r.get("Avg_Mdcr_Pymt_Amt"))
            ))

        conn.executemany("""
            INSERT OR REPLACE INTO cms_medicare_billing (
                npi, provider_last_org_name, provider_first_name,
                provider_entity_code, provider_type, provider_city,
                provider_zip5, hcpcs_code, hcpcs_desc, place_of_service,
                tot_benes, tot_srvcs, avg_submitted_chrg,
                avg_medicare_allowed, avg_medicare_payment
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, batch)
        conn.commit()

        total_saved += len(batch)
        print(f"Offset {offset}: saved {len(batch)} MN Medicare billing rows (total: {total_saved})")

        if len(rows) < batch_size:
            break

        offset += batch_size
        time.sleep(0.3)

    conn.close()
    print(f"\nFinished! {total_saved} Minnesota Medicare billing rows stored in {DB_PATH}")

if __name__ == "__main__":
    # Start with 10,000 rows to verify speed & test outlier queries;
    # set max_rows=500000 later to pull the entire state of Minnesota.
    pull_mn_medicare(max_rows=500000, batch_size=2000)
