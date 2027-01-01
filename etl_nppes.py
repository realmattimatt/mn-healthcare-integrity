import os
import sqlite3
import time
import requests
from normalize import normalize_name, normalize_address

NPPES_API = "https://npiregistry.cms.hhs.gov/api/"
DB_PATH = os.path.join("data", "mn_integrity.db")

def init_nppes_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS nppes_providers (
            npi TEXT PRIMARY KEY,
            entity_type TEXT,
            legal_business_name TEXT,
            norm_name TEXT,
            dba_name TEXT,
            auth_official_last TEXT,
            auth_official_first TEXT,
            auth_official_phone TEXT,
            practice_addr_1 TEXT,
            practice_addr_2 TEXT,
            practice_city TEXT,
            practice_zip5 TEXT,
            norm_practice_addr TEXT,
            mailing_addr_1 TEXT,
            norm_mailing_addr TEXT,
            taxonomy_code_1 TEXT,
            taxonomy_desc_1 TEXT,
            enumeration_date TEXT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_nppes_norm_addr ON nppes_providers(norm_practice_addr)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_nppes_norm_name ON nppes_providers(norm_name)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_nppes_official ON nppes_providers(auth_official_last, auth_official_first)")
    conn.commit()

def pull_nppes_by_zip_prefixes(prefixes):
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    init_nppes_table(conn)

    total_saved = 0

    for prefix in prefixes:
        skip = 0
        while skip <= 1000:
            params = {
                "version": "2.1",
                "enumeration_type": "NPI-2",  # Organizations only
                "state": "MN",
                "postal_code": f"{prefix}*",
                "limit": 200,
                "skip": skip
            }
            res = requests.get(NPPES_API, params=params, timeout=30)
            res.raise_for_status()
            data = res.json()
            results = data.get("results", [])

            if not results:
                break

            batch = []
            for item in results:
                npi = str(item.get("number") or "")
                basic = item.get("basic") or {}
                addresses = item.get("addresses") or []
                taxonomies = item.get("taxonomies") or []

                prac = next((a for a in addresses if a.get("address_purpose") == "LOCATION"), {})
                mail = next((a for a in addresses if a.get("address_purpose") == "MAILING"), {})
                primary_tax = next((t for t in taxonomies if t.get("primary")), taxonomies[0] if taxonomies else {})

                legal_name = basic.get("organization_name") or ""
                prac_z5 = (prac.get("postal_code") or "")[:5]
                mail_z5 = (mail.get("postal_code") or "")[:5]

                batch.append((
                    npi,
                    item.get("enumeration_type"),
                    legal_name,
                    normalize_name(legal_name),
                    basic.get("authorized_official_other_name") or "",
                    basic.get("authorized_official_last_name") or "",
                    basic.get("authorized_official_first_name") or "",
                    basic.get("authorized_official_telephone_number") or "",
                    prac.get("address_1") or "",
                    prac.get("address_2") or "",
                    prac.get("city") or "",
                    prac_z5,
                    normalize_address(prac.get("address_1"), prac.get("address_2"), prac_z5),
                    mail.get("address_1") or "",
                    normalize_address(mail.get("address_1"), mail.get("address_2"), mail_z5),
                    primary_tax.get("code") or "",
                    primary_tax.get("desc") or "",
                    basic.get("enumeration_date") or ""
                ))

            conn.executemany("""
                INSERT OR REPLACE INTO nppes_providers (
                    npi, entity_type, legal_business_name, norm_name, dba_name,
                    auth_official_last, auth_official_first, auth_official_phone,
                    practice_addr_1, practice_addr_2, practice_city, practice_zip5,
                    norm_practice_addr, mailing_addr_1, norm_mailing_addr,
                    taxonomy_code_1, taxonomy_desc_1, enumeration_date
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, batch)
            conn.commit()
            total_saved += len(batch)
            print(f"ZIP {prefix}* (skip={skip}): saved {len(batch)} orgs (total: {total_saved})")

            if len(results) < 200:
                break
            skip += 200
            time.sleep(0.2)

    conn.close()
    print(f"\nFinished! {total_saved} Minnesota organizational NPIs stored in {DB_PATH}")

if __name__ == "__main__":
    # Test with 2 prefixes first (e.g., 553 = NW Metro/Anoka/Oak Grove area, 554 = Minneapolis)
    # To run all of Minnesota later, use: [str(z) for z in range(550, 568)]
    test_prefixes = [str(z) for z in range(550, 568)]
    pull_nppes_by_zip_prefixes(test_prefixes)
