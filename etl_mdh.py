import csv
import glob
import os
import sqlite3
from normalize import normalize_name, normalize_address

RAW_DIR = os.path.join("data", "raw")
DB_PATH = os.path.join("data", "mn_integrity.db")

def init_mdh_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS mdh_licenses (
            hfid TEXT PRIMARY KEY,
            facility_name TEXT,
            norm_name TEXT,
            license_type TEXT,
            street_addr TEXT,
            city TEXT,
            county TEXT,
            zip5 TEXT,
            norm_addr TEXT,
            phone TEXT,
            administrator_name TEXT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_mdh_norm_name ON mdh_licenses(norm_name)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_mdh_norm_addr ON mdh_licenses(norm_addr)")
    conn.commit()

def get_col(row, *candidates):
    for key in row.keys():
        clean_k = key.strip().upper()
        for c in candidates:
            if c in clean_k:
                return (row[key] or "").strip()
    return ""

def load_all_mdh_csvs():
    csv_files = glob.glob(os.path.join(RAW_DIR, "*.csv"))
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
                hfid = get_col(row, "HFID", "PROVIDER ID", "ID") or f"{os.path.basename(filepath)}_{idx}"
                name = get_col(row, "PROVIDER NAME", "FACILITY NAME", "NAME")
                lic_type = get_col(row, "PROVIDER TYPE", "LICENSE", "GROUP", "CATEGORY")
                addr = get_col(row, "ADDRESS", "STREET")
                city = get_col(row, "CITY")
                county = get_col(row, "COUNTY")
                zip5 = get_col(row, "ZIP")[:5]
                phone = get_col(row, "PHONE", "TELEPHONE")
                admin = get_col(row, "ADMINISTRATOR", "CONTACT")

                batch.append((
                    hfid,
                    name,
                    normalize_name(name),
                    lic_type,
                    addr,
                    city,
                    county,
                    zip5,
                    normalize_address(addr, "", zip5),
                    phone,
                    admin
                ))

        conn.executemany("""
            INSERT OR REPLACE INTO mdh_licenses (
                hfid, facility_name, norm_name, license_type,
                street_addr, city, county, zip5, norm_addr,
                phone, administrator_name
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, batch)
        conn.commit()
        total_loaded += len(batch)
        print(f"Loaded {len(batch)} rows from {os.path.basename(filepath)}")

    total_unique = conn.execute("SELECT COUNT(*) FROM mdh_licenses").fetchone()[0]
    conn.close()
    print(f"\nDone! Processed {total_loaded} rows -> {total_unique} unique MDH facilities in {DB_PATH}")

if __name__ == "__main__":
    load_all_mdh_csvs()
