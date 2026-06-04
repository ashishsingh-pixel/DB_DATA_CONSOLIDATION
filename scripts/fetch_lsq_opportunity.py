import json
import csv
import sys
import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

import psycopg2
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

PG_HOST = os.getenv("POSTGRES_HOST", "localhost")
PG_PORT = os.getenv("POSTGRES_PORT", "5432")
PG_USER = os.getenv("POSTGRES_USER", "postgres")
PG_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")

DB_TABLES_PATH = Path(__file__).resolve().parent.parent / "db_tables.json"
TABLE_NAME = "lsq_opportunity"

QUERY = """
    SELECT * FROM "lsq_opportunity"
    WHERE created_on IS NOT NULL
      AND TRIM(created_on) <> ''
      AND (
        (TRIM(created_on) ~ '^[0-9]{1,2}-[0-9]{1,2}-[0-9]{4} [0-9]{2}:[0-9]{2}$'
          AND TO_TIMESTAMP(TRIM(created_on), 'DD-MM-YYYY HH24:MI') >= TO_TIMESTAMP(%s, 'YYYY-MM-DD')
          AND TO_TIMESTAMP(TRIM(created_on), 'DD-MM-YYYY HH24:MI') < TO_TIMESTAMP(%s, 'YYYY-MM-DD'))
        OR
        (TRIM(created_on) ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}'
          AND TO_TIMESTAMP(TRIM(created_on), 'YYYY-MM-DD HH24:MI:SS') >= TO_TIMESTAMP(%s, 'YYYY-MM-DD')
          AND TO_TIMESTAMP(TRIM(created_on), 'YYYY-MM-DD HH24:MI:SS') < TO_TIMESTAMP(%s, 'YYYY-MM-DD'))
      )
"""


def get_dbs_for_table() -> list[str]:
    with open(DB_TABLES_PATH) as f:
        db_tables = json.load(f)
    return [db for db, tables in db_tables.items() if TABLE_NAME in tables]


def fetch_from_db(db_name: str, start_date: str, end_date: str) -> list[dict]:
    results = []
    try:
        conn = psycopg2.connect(
            host=PG_HOST, port=PG_PORT, user=PG_USER, password=PG_PASSWORD, dbname=db_name
        )
        with conn.cursor() as cur:
            cur.execute(QUERY, (start_date, end_date, start_date, end_date))
            columns = [desc[0] for desc in cur.description]
            for row in cur.fetchall():
                row_dict = {col: (str(val) if val is not None else "") for col, val in zip(columns, row)}
                row_dict["_source_db"] = db_name
                results.append(row_dict)
        conn.close()
        print(f"  {db_name}: {len(results)} rows")
    except Exception as e:
        print(f"  {db_name}: ERROR - {e}")
    return results


def main():
    start_date = sys.argv[1] if len(sys.argv) > 1 else "2025-01-01"
    end_date = sys.argv[2] if len(sys.argv) > 2 else "2025-05-01"
    output_file = sys.argv[3] if len(sys.argv) > 3 else "lsq_opportunity.csv"

    dbs = get_dbs_for_table()
    print(f"Fetching {TABLE_NAME} ({start_date} to {end_date}) from {len(dbs)} databases...")

    all_results = []
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {executor.submit(fetch_from_db, db, start_date, end_date): db for db in dbs}
        for future in as_completed(futures):
            all_results.extend(future.result())

    if not all_results:
        print("No data found.")
        return

    # Collect all possible field names across all DBs
    all_fields = dict.fromkeys(k for row in all_results for k in row.keys())
    fieldnames = list(all_fields.keys())
    with open(output_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(all_results)

    print(f"\nDone! Written {len(all_results)} rows to {output_file}")


if __name__ == "__main__":
    main()
