import os
import re
import sqlite3
import time
import requests

BASE_API = "https://api.usaspending.gov/api/v2"
SEARCH_URL = f"{BASE_API}/search/spending_by_award/"
DB_PATH = os.path.join("data", "mn_integrity.db")

EXCLUDE_KEYWORDS = (
    "UNIVERSITY", "COLLEGE", "REGENTS",
    "MAYO", "ALLINA", "FAIRVIEW", "HEALTHPARTNERS",
    "ESSENTIA", "SANFORD", "CENTRACARE", "CHILDRENS",
    "HENNEPIN HEALTHCARE", "PARK NICOLLET", "NORTH MEMORIAL",
    "STATE OF MINNESOTA", "MINNESOTA DEPARTMENT", "COUNTY", "CITY OF"
)

SUFFIX_MAP = {
    r'\bSTREET\b': 'ST', r'\bAVENUE\b': 'AVE', r'\bROAD\b': 'RD',
    r'\bBOULEVARD\b': 'BLVD', r'\bDRIVE\b': 'DR', r'\bLANE\b': 'LN',
    r'\bSUITE\b': 'STE', r'\bAPARTMENT\b': 'APT', r'\bNORTH\b': 'N',
    r'\bSOUTH\b': 'S', r'\bEAST\b': 'E', r'\bWEST\b': 'W'
}

def normalize_name(name: str) -> str:
    if not name:
        return ""
    s = re.sub(r'[^A-Z0-9\s]', '', name.upper())
    s = re.sub(r'\b(LLC|INC|INCORPORATED|CORP|CORPORATION|LLP|PA|PC|LTD|CO|THE)\b', '', s)
    return re.sub(r'\s+', ' ', s).strip()

def normalize_address(addr1: str, addr2: str = "", zip5: str = "") -> str:
    raw = f"{addr1 or ''} {addr2 or ''}".upper()
    raw = re.sub(r'[^A-Z0-9\s]', ' ', raw)
    for pattern, replacement in SUFFIX_MAP.items():
        raw = re.sub(pattern, replacement, raw)
    clean_street = re.sub(r'\s+', ' ', raw).strip()
    z = (zip5 or "")[:5]
    return f"{clean_street}|{z}" if clean_street else ""

def init_db():
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS hhs_awards (
            award_id TEXT PRIMARY KEY,
            generated_internal_id TEXT,
            recipient_uei TEXT,
            recipient_name TEXT,
            norm_name TEXT,
            recipient_addr TEXT,
            recipient_city TEXT,
            recipient_state TEXT,
            recipient_zip5 TEXT,
            norm_addr TEXT,
            awarding_sub_agency TEXT,
            total_obligation REAL,
            start_date TEXT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_awards_norm_name ON hhs_awards(norm_name)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_awards_norm_addr ON hhs_awards(norm_addr)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_awards_uei ON hhs_awards(recipient_uei)")
    conn.commit()
    return conn

def fetch_and_save(limit=50):
    conn = init_db()
    payload = {
        "fields": [
            "Award ID",
            "Recipient Name",
            "Award Amount",
            "Awarding Sub Agency",
            "Place of Performance Zip5",
            "Start Date"
        ],
        "filters": {
            "award_type_codes": ["02", "03", "04", "05"],
            "agencies": [
                {
                    "type": "awarding",
                    "tier": "toptier",
                    "name": "Department of Health and Human Services"
                }
            ],
            "place_of_performance_locations": [
                {"country": "USA", "state": "MN"}
            ],
            "recipient_type_names": [
                "nonprofit",
                "for_profit",
                "small_business"
            ]
        },
        "limit": limit,
        "page": 1,
        "sort": "Award Amount",
        "order": "desc"
    }

    res = requests.post(SEARCH_URL, json=payload, timeout=30)
    res.raise_for_status()
    results = res.json().get("results", [])

    filtered = [
        row for row in results
        if not any(word in (row.get("Recipient Name") or "").upper() for word in EXCLUDE_KEYWORDS)
    ]

    saved_count = 0
    for row in filtered:
        internal_id = row.get("generated_internal_id")
        if not internal_id:
            continue

        detail_url = f"{BASE_API}/awards/{internal_id}/"
        detail_res = requests.get(detail_url, timeout=30)
        detail_res.raise_for_status()
        detail = detail_res.json()

        recipient = detail.get("recipient") or {}
        loc = recipient.get("location") or {}

        name = recipient.get("recipient_name") or row.get("Recipient Name") or ""
        uei = recipient.get("recipient_uei") or ""
        addr1 = loc.get("address_line1") or ""
        addr2 = loc.get("address_line2") or ""
        city = loc.get("city_name") or ""
        state = loc.get("state_code") or ""
        zip5 = (loc.get("zip5") or "")[:5]
        full_street = f"{addr1} {addr2}".strip()

        conn.execute("""
            INSERT OR REPLACE INTO hhs_awards (
                award_id, generated_internal_id, recipient_uei,
                recipient_name, norm_name, recipient_addr,
                recipient_city, recipient_state, recipient_zip5,
                norm_addr, awarding_sub_agency, total_obligation, start_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            row.get("Award ID"),
            internal_id,
            uei,
            name,
            normalize_name(name),
            full_street,
            city,
            state,
            zip5,
            normalize_address(addr1, addr2, zip5),
            row.get("Awarding Sub Agency"),
            row.get("Award Amount") or 0.0,
            row.get("Start Date")
        ))
        saved_count += 1
        print(f"Saved [{saved_count}/{len(filtered)}]: {name} ({uei})")
        time.sleep(0.2)

    conn.commit()
    conn.close()
    print(f"\nDone! {saved_count} awards saved to {DB_PATH}")

if __name__ == "__main__":
    fetch_and_save(limit=50)
