import csv
import glob
import os
import sqlite3
from normalize import normalize_name, normalize_address

RAW_DIR = os.path.join("data", "raw")
DB_PATH = os.path.join("data", "mn_integrity.db")

def init_mdh_table(conn):
    conn.execute("DROP TABLE IF EXISTS mdh_licenses")
    conn.execute("""
        CREATE TABLE mdh_licenses (
            hfid TEXT PRIMARY KEY,
            license_number TEXT,
            facility_name TEXT,
            license_name TEXT,
            norm_name TEXT,
            provider_type TEXT,
            license_type TEXT,
            physical_addr TEXT,
            physical_city TEXT,
            county TEXT,
            physical_zip5 TEXT,
            norm_physical_addr TEXT,
            mailing_addr TEXT,
            mailing_zip5 TEXT,
            norm_mailing_addr TEXT,
            phone TEXT,
            administrator_name TEXT,
            effective_date TEXT,
            expiration_date TEXT,
            latitude REAL,
            longitude REAL
        )
    """)
    conn.execute("CREATE INDEX idx_mdh_norm_name ON mdh_licenses(norm_name)")
    conn.execute("CREATE INDEX idx_mdh_phys_addr ON mdh_licenses(norm_physical_addr)")
    conn.execute("CREATE INDEX idx_mdh_mail_addr ON mdh_licenses(norm_mailing_addr)")
    conn.execute("CREATE INDEX idx_mdh_admin ON mdh_licenses(administrator_name)")
    conn.commit()

def load_all_mdh_csvs():
    csv_files = glob.glob(os.path.join(RAW_DIR, "mdh_*.csv"))
    if not csv_files:
        print(f"No CSV files found in {RAW_DIR}")
        return

    conn = sqlite3.connect(DB_PATH)
    init_mdh_table(conn)

    total_loaded = 0
    for filepath in csv_files:
        batch = []
        with open(filepath, mode="r", encoding="utf-8-sig", errors="replace") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader, start=1):
                hfid = (row.get("hfid") or "").strip() or f"{os.path.basename(filepath)}_{idx}"
                name = (row.get("provider_name") or "").strip()
                lic_name = (row.get("license_name") or "").strip()
                phys_addr = (row.get("physical_address") or "").strip()
                phys_zip = (row.get("physical_zip") or "").strip()[:5]
                mail_addr = (row.get("mailing_address") or "").strip()
                mail_zip = (row.get("mailing_zip") or "").strip()[:5]

                try:
                    lat = float(row["latitude"]) if row.get("latitude") else None
                    lon = float(row["longitude"]) if row.get("longitude") else None
                except ValueError:
                    lat, lon = None, None

                batch.append((
                    hfid,
                    (row.get("license_number") or "").strip(),
                    name,
                    lic_name,
                    normalize_name(name),
                    (row.get("provider_type") or "").strip(),
                    (row.get("license_type") or "").strip(),
                    phys_addr,
                    (row.get("physical_city") or "").strip(),
                    (row.get("county_name") or "").strip(),
                    phys_zip,
                    normalize_address(phys_addr, "", phys_zip),
                    mail_addr,
                    mail_zip,
                    normalize_address(mail_addr, "", mail_zip),
                    (row.get("telephone") or "").strip(),
                    (row.get("adminstrator/authorized_agent") or "").strip(),
                    (row.get("effective_date") or "").strip(),
                    (row.get("expiration_date") or "").strip(),
                    lat,
                    lon
                ))

        conn.executemany("""
            INSERT OR REPLACE INTO mdh_licenses (
                hfid, license_number, facility_name, license_name, norm_name,
                provider_type, license_type, physical_addr, physical_city, county,
                physical_zip5, norm_physical_addr, mailing_addr, mailing_zip5,
                norm_mailing_addr, phone, administrator_name,
                effective_date, expiration_date, latitude, longitude
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, batch)
        conn.commit()
        total_loaded += len(batch)
        print(f"Loaded {len(batch)} rows from {os.path.basename(filepath)}")

    total_unique = conn.execute("SELECT COUNT(*) FROM mdh_licenses").fetchone()[0]
    conn.close()
    print(f"\nDone! Processed {total_loaded} rows -> {total_unique} unique MDH facilities in {DB_PATH}")

if __name__ == "__main__":
    load_all_mdh_csvs()
