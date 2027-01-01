import csv
import os
import sqlite3

DB_PATH = os.path.join("data", "mn_integrity.db")
SQL_PATH = os.path.join("sql", "views_and_queries.sql")
REPORT_DIR = os.path.join("data", "reports")

VIEWS = [
    "v_unlicensed_clusters",
    "v_grant_licensure_gaps",
    "v_medicare_upcoding",
    "v_mdh_shared_agents",
    "v_cross_registry_operators",
    "v_oig_exclusion_matches",
    "v_entity_scorecard",
    "v_oig_address_links",
    "v_medicare_volume_outliers",
    "v_dhs_enforcement_links",
    "v_phoenix_entities"
    ]

def run_reports():
    os.makedirs(REPORT_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)

    if os.path.exists(SQL_PATH):
        with open(SQL_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())

    for view_name in VIEWS:
        cursor = conn.execute(f"SELECT * FROM {view_name}")
        headers = [col[0] for col in cursor.description]
        rows = cursor.fetchall()

        out_path = os.path.join(REPORT_DIR, f"{view_name}.csv")
        with open(out_path, "w", newline="", encoding="utf-8") as out_f:
            writer = csv.writer(out_f)
            writer.writerow(headers)
            writer.writerows(rows)

        print(f"Exported {len(rows):>3} rows -> {out_path}")

    conn.close()

if __name__ == "__main__":
    run_reports()
