import csv
import glob
import os
import sqlite3
from normalize import normalize_name, normalize_address

RAW_DIR = os.path.join("data", "raw")
DB_PATH = os.path.join("data", "mn_integrity.db")

def init_dhs_table(conn):
    conn.execute("DROP TABLE IF EXISTS dhs_licenses")
    conn.execute("""
        CREATE TABLE dhs_licenses (
            license_id TEXT PRIMARY KEY,
            program_name TEXT,
            norm_name TEXT,
            license_holder TEXT,
            norm_holder TEXT,
            license_type TEXT,
            license_status TEXT,
            street_addr TEXT,
            city TEXT,
            county TEXT,
            zip5 TEXT,
            norm_addr TEXT,
            phone TEXT,
            capacity TEXT,
            expiration_date TEXT
        )
    """)
    conn.execute("CREATE INDEX idx_dhs_norm_name ON dhs_licenses(norm_name)")
    conn.execute("CREATE INDEX idx_dhs_norm_holder ON dhs_licenses(norm_holder)")
    conn.execute("CREATE INDEX idx_dhs_norm_addr ON dhs_licenses(norm_addr)")
    conn.execute("CREATE INDEX idx_dhs_status ON dhs_licenses(license_status)")
    conn.commit()

def get_col(row, *candidates):
    for key in row.keys():
        clean_k = key.strip().upper()
        for c in candidates:
            if c in clean_k:
                return (row[key] or "").strip()
    return ""

def load_all_dhs_csvs():
    csv_files = glob.glob(os.path.join(RAW_DIR, "dhs_*.csv"))
    if not csv_files:
        print(f"No dhs_*.csv files found in {RAW_DIR}")
        return

    conn = sqlite3.connect(DB_PATH)
    init_dhs_table(conn)

    total_loaded = 0
    for filepath in csv_files:
        batch = []
        with open(filepath, mode="r", encoding="utf-8-sig", errors="replace") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader, start=1):
                lic_id = (
                    get_col(row, "LICENSE NUMBER", "LICENSE #", "LICENSE ID", "ID")
                    or f"{os.path.basename(filepath)}_{idx}"
                )
                prog_name = get_col(row, "PROGRAM NAME", "FACILITY NAME", "NAME")
                holder = get_col(row, "LICENSE HOLDER", "HOLDER", "OPERATOR", "OWNER")
                lic_type = get_col(row, "SERVICE TYPE", "PROGRAM TYPE", "LICENSE TYPE", "TYPE")
                status = get_col(row, "LICENSE STATUS", "STATUS")
                addr = get_col(row, "ADDRESS", "STREET")
                city = get_col(row, "CITY")
                county = get_col(row, "COUNTY")
                zip5 = get_col(row, "ZIP")[:5]
                phone = get_col(row, "PHONE", "TELEPHONE")
                cap = get_col(row, "CAPACITY")
                exp = get_col(row, "EXPIRATION", "EXPIRE")

                batch.append((
                    lic_id,
                    prog_name,
                    normalize_name(prog_name),
                    holder,
                    normalize_name(holder),
                    lic_type,
                    status,
                    addr,
                    city,
                    county,
                    zip5,
                    normalize_address(addr, "", zip5),
                    phone,
                    cap,
                    exp
                ))

        conn.executemany("""
            INSERT OR REPLACE INTO dhs_licenses (
                license_id, program_name, norm_name, license_holder, norm_holder,
                license_type, license_status, street_addr, city, county,
                zip5, norm_addr, phone, capacity, expiration_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, batch)
        conn.commit()
        total_loaded += len(batch)
        print(f"Loaded {len(batch)} rows from {os.path.basename(filepath)}")

    total_unique = conn.execute("SELECT COUNT(*) FROM dhs_licenses").fetchone()[0]
    conn.close()
    print(f"\nDone! Processed {total_loaded} rows -> {total_unique} unique DHS licenses in {DB_PATH}")

if __name__ == "__main__":
    load_all_dhs_csvs()
