from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import psycopg

LANDING = Path("/data/landing")
TRANSFORMS = [Path("/sql/02_staging.sql"), Path("/sql/02_staging_legacy.sql"), Path("/sql/03_mart.sql")]

# NEW: какие файлы бывают -> в какую raw-таблицу -> какие колонки ожидаем
SOURCES = {
    "kiln_readings*.csv": (
        "raw.kiln_readings",
        ["ts", "kiln", "temp_c", "o2_pct", "kg_h"],
    ),
    "legacy_kiln_daily_*.csv": (
        "raw.legacy_kiln_daily",
        ["day", "kiln", "frit_code", "run_hours", "output_kg", "avg_temp_c", "downtime_min"],
    ),
}

print(f"=== ETL start {datetime.now(timezone.utc).isoformat(timespec='seconds')} ===")

with psycopg.connect() as conn, conn.cursor() as cur:

    # --- 1. EXTRACT + LOAD: CSV -> raw, по таблице SOURCES ------------------
    known = set()                                       # какие файлы мы узнали
    for pattern, (table, columns) in SOURCES.items():   # для КАЖДОГО типа файлов:
        # INSERT собираем из конфига (имена из нашего кода, не от пользователя)
        col_list = ", ".join(columns)
        placeholders = ", ".join(["%s"] * (len(columns) + 2))
        insert_sql = (f"INSERT INTO {table} (source_file, row_num, {col_list}) "
                      f"VALUES ({placeholders}) "
                      f"ON CONFLICT (source_file, row_num) DO NOTHING")
        count_sql = f"SELECT count(*) FROM {table} WHERE source_file = %s"

        for path in sorted(LANDING.glob(pattern)):      #   для КАЖДОГО такого файла:
            known.add(path.name)
            df = pd.read_csv(path, dtype=str, keep_default_na=False)

            # валидация схемы: колонки ровно те, что ждём?
            if list(df.columns) != columns:
                print(f"[warn]     {path.name}: unexpected columns {list(df.columns)} -> skipped")
                continue

            rows = []
            for i, r in df.iterrows():                  #     для КАЖДОЙ строки:
                values = [r[c] for c in columns]        #       значения по списку колонок
                rows.append(tuple([path.name, i + 1] + values))

            cur.execute(count_sql, (path.name,))
            before = cur.fetchone()[0]
            cur.executemany(insert_sql, rows)
            cur.execute(count_sql, (path.name,))
            inserted = cur.fetchone()[0] - before
            print(f"[raw]      {path.name}: read={len(df)} inserted={inserted} skipped={len(df) - inserted}")

    # незнакомые файлы: не падаем, но громко сообщаем
    for path in sorted(LANDING.glob("*.csv")):
        if path.name not in known:
            print(f"[warn]     {path.name}: unknown file type -> skipped")

    # --- 2. TRANSFORM: SQL-файлы по порядку ---------------------------------
    cur.execute("SELECT count(*) FROM staging.kiln_readings")
    stg_before = cur.fetchone()[0]

    for sql_file in TRANSFORMS:
        cur.execute(sql_file.read_text())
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
