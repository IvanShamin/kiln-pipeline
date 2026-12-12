from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import psycopg

LANDING = Path("/data/landing")
TRANSFORMS = [Path("/sql/02_staging.sql"), Path("/sql/03_mart.sql")]   # по порядку

INSERT_SQL = """
    INSERT INTO raw.kiln_readings (source_file, row_num, ts, kiln, temp_c, o2_pct, kg_h)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (source_file, row_num) DO NOTHING
"""

print(f"=== ETL start {datetime.now(timezone.utc).isoformat(timespec='seconds')} ===")

# одна транзакция на весь запуск: всё или ничего
with psycopg.connect() as conn, conn.cursor() as cur:

    # --- 1. EXTRACT + LOAD: CSV -> raw -------------------------------------
    for path in sorted(LANDING.glob("*.csv")):
        df = pd.read_csv(path, dtype=str, keep_default_na=False)

        rows = []
        for i, r in df.iterrows():
            rows.append((path.name, i + 1,
                         r["ts"], r["kiln"], r["temp_c"], r["o2_pct"], r["kg_h"]))

        cur.execute("SELECT count(*) FROM raw.kiln_readings WHERE source_file = %s", (path.name,))
        before = cur.fetchone()[0]
        cur.executemany(INSERT_SQL, rows)
        cur.execute("SELECT count(*) FROM raw.kiln_readings WHERE source_file = %s", (path.name,))
        inserted = cur.fetchone()[0] - before

        print(f"[raw]      {path.name}: read={len(df)} inserted={inserted} skipped={len(df) - inserted}")

    # --- 2. TRANSFORM: SQL-файлы по порядку ---------------------------------
    cur.execute("SELECT count(*) FROM staging.kiln_readings")
    stg_before = cur.fetchone()[0]

    for sql_file in TRANSFORMS:                  # для каждого SQL-файла:
        cur.execute(sql_file.read_text())        #   выполнить его целиком
        print(f"[sql]      {sql_file.name}: ok")

    cur.execute("SELECT count(*) FROM staging.kiln_readings")
    print(f"[staging]  inserted={cur.fetchone()[0] - stg_before}")

    cur.execute("SELECT count(*) FROM mart.kiln_hourly WHERE updated_at = now()")
    print(f"[mart]     hours upserted={cur.fetchone()[0]}")

    # --- 3. LOG: брак ЭТОГО запуска ----------------------------------------
    cur.execute("""
        SELECT reason, count(*) FROM staging.rejects
        WHERE rejected_at = now()
        GROUP BY reason ORDER BY 2 DESC
    """)
    rejects = cur.fetchall()
    if not rejects:
        print("[rejects]  none")
    for reason, n in rejects:
        print(f"[rejects]  {reason}: {n}")

print("=== ETL done ===")
