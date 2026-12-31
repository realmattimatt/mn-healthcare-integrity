import csv
import os
import sqlite3
from normalize import normalize_name

CSV_PATH = os.path.join("data", "raw", "oig_leie.csv")
DB_PATH = os.path.join("data", "mn_integrity.db")

def init_oig_table(conn):
    conn.execute("DROP TABLE IF EXISTS oig_exclusions")
    conn.execute("""
        CREATE TABLE oig_exclusions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            last_name TEXT,
            first_name TEXT,
            mid_name TEXT,
            full_person_name TEXT,
            bus_name TEXT,
            norm_bus_name TEXT,
            general_role TEXT,
            specialty TEXT,
            npi TEXT,
            dob TEXT,
            address TEXT,
            city TEXT,
            state TEXT,
            zip5 TEXT,
            excl_type TEXT,
            excl_date TEXT
        )
    """)
    conn.execute("CREATE INDEX idx_oig_person ON oig_exclusions(full_person_name)")
    conn.execute("CREATE INDEX idx_oig_bus ON oig_exclusions(norm_bus_name)")
    conn.execute("CREATE INDEX idx_oig_npi ON oig_exclusions(npi)")
    conn.execute("CREATE INDEX idx_oig_state ON oig_exclusions(state)")
    conn.commit()

def load_oig_csv():
    if not os.path.exists(CSV_PATH):
        print(f"File not found: {CSV_PATH}")
        print("Download the Updated LEIE Database CSV and save it as data/raw/oig_leie.csv")
        return

    conn = sqlite3.connect(DB_PATH)
    init_oig_table(conn)

    batch = []
    skipped_reinstated = 0

    with open(CSV_PATH, mode="r", encoding="utf-8-sig", errors="replace") as f:
        reader = csv.DictReader(f)
        for row in reader:
            reindate = (row.get("REINDATE") or "").strip()
            if reindate and reindate != "00000000":
                skipped_reinstated += 1
                continue

            last = (row.get("LASTNAME") or "").strip().upper()
            first = (row.get("FIRSTNAME") or "").strip().upper()
            mid = (row.get("MIDNAME") or "").strip().upper()
            bus = (row.get("BUSNAME") or "").strip()
            npi = (row.get("NPI") or "").strip()
            if npi == "0000000000":
                npi = ""

            full_person = f"{first} {last}".strip() if (first or last) else ""

            batch.append((
                last,
                first,
                mid,
                full_person,
                bus,
                normalize_name(bus),
                (row.get("GENERAL") or "").strip(),
                (row.get("SPECIALTY") or "").strip(),
                npi,
                (row.get("DOB") or "").strip(),
                (row.get("ADDRESS") or "").strip(),
                (row.get("CITY") or "").strip().upper(),
                (row.get("STATE") or "").strip().upper(),
                (row.get("ZIP") or "").strip()[:5],
                (row.get("EXCLTYPE") or "").strip(),
                (row.get("EXCLDATE") or "").strip()
            ))

    conn.executemany("""
        INSERT INTO oig_exclusions (
            last_name, first_name, mid_name, full_person_name,
            bus_name, norm_bus_name, general_role, specialty,
            npi, dob, address, city, state, zip5, excl_type, excl_date
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, batch)
    conn.commit()
    conn.close()
    print(f"Loaded {len(batch)} active federal exclusions into {DB_PATH} (skipped {skipped_reinstated} reinstated).")

if __name__ == "__main__":
    load_oig_csv()
