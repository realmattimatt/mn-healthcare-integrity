import csv
import os
import sqlite3
from normalize import normalize_name, normalize_address
import argparse
import re
import urllib.parse
import requests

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
            norm_address TEXT,
            excl_type TEXT,
            excl_date TEXT
        )
    """)
    conn.execute("CREATE INDEX idx_oig_person ON oig_exclusions(full_person_name)")
    conn.execute("CREATE INDEX idx_oig_bus ON oig_exclusions(norm_bus_name)")
    conn.execute("CREATE INDEX idx_oig_npi ON oig_exclusions(npi)")
    conn.execute("CREATE INDEX idx_oig_state ON oig_exclusions(state)")
    conn.execute("CREATE INDEX idx_oig_addr ON oig_exclusions(norm_address)")
    conn.commit()
    
LEIE_PAGE_URL = "https://oig.hhs.gov/exclusions/leie-database-supplement-downloads/"

def fetch_latest_leie_csv():
    print(f"Checking HHS-OIG LEIE download page: {LEIE_PAGE_URL}")
    headers = {"User-Agent": "Mozilla/5.0 (mn-healthcare-integrity-etl)"}
    resp = requests.get(LEIE_PAGE_URL, headers=headers, timeout=30)
    resp.raise_for_status()

    match = re.search(
        r'href=["\']([^"\']+\.csv)["\'][^>]*>[^<]*Updated LEIE Database',
        resp.text,
        flags=re.IGNORECASE,
    )
    if not match:
        match = re.search(
            r'href=["\']([^"\']*(?:UPDATED|EXCL)\.csv)["\']',
            resp.text,
            flags=re.IGNORECASE,
        )
    if not match:
        raise RuntimeError("Could not locate the Updated LEIE Database CSV link on the HHS-OIG page.")

    csv_url = urllib.parse.urljoin(LEIE_PAGE_URL, match.group(1))
    print(f"Downloading latest LEIE CSV from: {csv_url}")
    os.makedirs(os.path.dirname(CSV_PATH), exist_ok=True)

    with requests.get(csv_url, headers=headers, stream=True, timeout=60) as dl:
        dl.raise_for_status()
        with open(CSV_PATH, "wb") as f:
            for chunk in dl.iter_content(chunk_size=65536):
                if chunk:
                    f.write(chunk)

    size_mb = os.path.getsize(CSV_PATH) / (1024 * 1024)
    print(f"Saved {CSV_PATH} ({size_mb:.2f} MB)")


def load_oig_csv():
    if not os.path.exists(CSV_PATH):
        print(f"File not found: {CSV_PATH}")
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

            addr = (row.get("ADDRESS") or "").strip()
            state = (row.get("STATE") or "").strip().upper()
            zip5 = (row.get("ZIP") or "").strip()[:5]
            norm_addr = normalize_address(addr, "", zip5) if state == "MN" else ""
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
                addr,
                (row.get("CITY") or "").strip().upper(),
                state,
                zip5,
                norm_addr,
                (row.get("EXCLTYPE") or "").strip(),
                (row.get("EXCLDATE") or "").strip()
            ))

    conn.executemany("""
        INSERT INTO oig_exclusions (
            last_name, first_name, mid_name, full_person_name,
            bus_name, norm_bus_name, general_role, specialty,
            npi, dob, address, city, state, zip5, norm_address, excl_type, excl_date
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, batch)
    conn.commit()
    conn.close()
    print(f"Loaded {len(batch)} active federal exclusions with normalized MN addresses.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest HHS-OIG LEIE exclusion CSV into SQLite.")
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="Automatically download the latest monthly Updated LEIE Database CSV from HHS-OIG before loading.",
    )
    args = parser.parse_args()

    if args.fetch:
        fetch_latest_leie_csv()

    load_oig_csv()
