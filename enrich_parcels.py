import os
import sqlite3
import time
import requests

DB_PATH = os.path.join("data", "mn_integrity.db")

CENSUS_GEO_API = "https://" + "geocoding.geo.census.gov/geocoder/locations/onelineaddress"
METRO_PARCEL_API = (
    "https://"
    + "arcgis.metc.state.mn.us/data1/rest/services/parcels/Parcels_Aggregate/MapServer/0/query"
)

def init_parcel_table(conn):
    conn.execute("DROP TABLE IF EXISTS parcel_enrichment")
    conn.execute("""
        CREATE TABLE parcel_enrichment (
            norm_addr TEXT PRIMARY KEY,
            census_match TEXT,
            matched_address TEXT,
            latitude REAL,
            longitude REAL,
            county_id TEXT,
            pin TEXT,
            use_class_1 TEXT,
            use_class_2 TEXT,
            owner_name TEXT,
            taxpayer_name TEXT,
            homestead TEXT
        )
    """)
    conn.commit()

def get_flagged_addresses(conn):
    addrs = set()
    for view in ("v_unlicensed_clusters", "v_mdh_shared_agents"):
        col = "norm_practice_addr" if view == "v_unlicensed_clusters" else "norm_mailing_addr"
        try:
            rows = conn.execute(f"SELECT DISTINCT {col} FROM {view}").fetchall()
            for (addr,) in rows:
                if addr and not addr.startswith("PO BOX"):
                    addrs.add(addr)
        except sqlite3.OperationalError:
            pass
    return sorted(addrs)

def geocode_census(norm_addr):
    parts = norm_addr.split("|")
    street = parts[0]
    zip5 = parts[1] if len(parts) > 1 else ""
    one_line = f"{street}, MN {zip5}".strip()

    params = {
        "address": one_line,
        "benchmark": "Public_AR_Current",
        "format": "json"
    }
    res = requests.get(CENSUS_GEO_API, params=params, timeout=20)
    res.raise_for_status()
    matches = res.json().get("result", {}).get("addressMatches", [])
    if not matches:
        return None
    top = matches[0]
    coords = top.get("coordinates", {})
    return {
        "matched_address": top.get("matchedAddress", ""),
        "lon": coords.get("x"),
        "lat": coords.get("y")
    }

def query_metro_parcel(lon, lat):
    params = {
        "geometry": f"{lon},{lat}",
        "geometryType": "esriGeometryPoint",
        "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "distance": 35,
        "units": "esriSRUnit_Meter",
        "outFields": "*",
        "returnGeometry": "false",
        "f": "json"
    }
    res = requests.get(METRO_PARCEL_API, params=params, timeout=20)
    res.raise_for_status()
    features = res.json().get("features", [])
    if not features:
        return {}
    return features[0].get("attributes", {})

def enrich_all():
    conn = sqlite3.connect(DB_PATH)
    init_parcel_table(conn)

    flagged = get_flagged_addresses(conn)
    print(f"Enriching {len(flagged)} unique non-PO-Box flagged addresses...\n")

    for idx, norm_addr in enumerate(flagged, start=1):
        try:
            geo = geocode_census(norm_addr)
            if not geo:
                conn.execute(
                    "INSERT OR REPLACE INTO parcel_enrichment (norm_addr, census_match) VALUES (?, ?)",
                    (norm_addr, "NO_MATCH")
                )
                conn.commit()
                print(f"[{idx}/{len(flagged)}] {norm_addr} -> Census NO_MATCH")
                continue

            parcel = query_metro_parcel(geo["lon"], geo["lat"])
            use1 = (
                parcel.get("USE1_DESC")
                or parcel.get("USECLASS1")
                or parcel.get("LANDUSE")
                or "NO_PARCEL_HIT"
            )
            owner = parcel.get("OWN_NAME") or parcel.get("OWNER_NAME") or ""
            taxpayer = parcel.get("TAX_NAME") or ""
            homestead = parcel.get("HOMESTEAD") or ""

            conn.execute("""
                INSERT OR REPLACE INTO parcel_enrichment (
                    norm_addr, census_match, matched_address, latitude, longitude,
                    county_id, pin, use_class_1, use_class_2, owner_name, taxpayer_name, homestead
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                norm_addr,
                "MATCH",
                geo["matched_address"],
                geo["lat"],
                geo["lon"],
                parcel.get("CO_NAME") or parcel.get("COUNTY_ID") or "",
                parcel.get("PIN") or "",
                use1,
                parcel.get("USE2_DESC") or "",
                owner,
                taxpayer,
                homestead
            ))
            conn.commit()
            print(f"[{idx}/{len(flagged)}] {norm_addr} -> {use1} | Owner: {owner} | Homestead: {homestead}")
        except Exception as e:
            print(f"[{idx}/{len(flagged)}] {norm_addr} -> Error: {e}")

        time.sleep(0.25)

    conn.close()
    print("\nDone! Parcel enrichment saved to parcel_enrichment table.")

if __name__ == "__main__":
    enrich_all()
