from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import psycopg

LANDING = Path("/data/landing")
TRANSFORMS = [
    Path("/sql/02_staging.sql"),
    Path("/sql/02_staging_legacy.sql"),
    Path("/sql/02_staging_bags.sql"),
    Path("/sql/03_mart.sql"),
    Path("/sql/04_mart_daily.sql"),
]
STAGING_TABLES = ["staging.kiln_readings", "staging.legacy_kiln_daily",
                  "staging.bags", "staging.lab_samples"]

# какие файлы бывают -> в какую raw-таблицу -> какие колонки ожидаем
SOURCES = {
    "kiln_readings.csv": (
        "raw.kiln_readings",
        ["ts", "kiln", "temp_c", "o2_pct", "kg_h"],
    ),
    "kiln_readings_v2*.csv": (
        "raw.kiln_readings",
        ["ts", "kiln", "feeder_hz", "kg_h", "gas_m3h", "temp_c", "o2_pct"],
    ),
    "legacy_kiln_daily_*.csv": (
        "raw.legacy_kiln_daily",
        ["day", "kiln", "frit_code", "run_hours", "output_kg", "avg_temp_c", "downtime_min"],
    ),
    "bags_*.csv": (
        "raw.bags",
        ["bag_id", "kiln", "frit_code", "filled_at", "weight_kg"],
    ),
    "lab_*.csv": (
        "raw.lab_samples",
        ["bag_id", "sampled_at", "moisture_pct", "d50_um", "color_de", "viscosity_s", "result"],
    ),
}

# журнал файлов: какой размер файла мы уже видели и загрузили
FILE_LOG_GET = "SELECT size_bytes FROM raw.file_log WHERE source_file = %s"
FILE_LOG_PUT = """
    INSERT INTO raw.file_log (source_file, size_bytes, rows_loaded)
    VALUES (%s, %s, %s)
    ON CONFLICT (source_file) DO UPDATE
    SET size_bytes = EXCLUDED.size_bytes,
        rows_loaded = EXCLUDED.rows_loaded,
        updated_at = now()
"""

print(f"=== ETL start {datetime.now(timezone.utc).isoformat(timespec='seconds')} ===")

with psycopg.connect() as conn, conn.cursor() as cur:

    # --- 1. EXTRACT + LOAD: CSV -> raw, по таблице SOURCES ------------------
    known = set()
    for pattern, (table, columns) in SOURCES.items():
        col_list = ", ".join(columns)
        placeholders = ", ".join(["%s"] * (len(columns) + 2))
        insert_sql = (f"INSERT INTO {table} (source_file, row_num, {col_list}) "
                      f"VALUES ({placeholders}) "
                      f"ON CONFLICT (source_file, row_num) DO NOTHING")
        count_sql = f"SELECT count(*) FROM {table} WHERE source_file = %s"

        for path in sorted(LANDING.glob(pattern)):
            known.add(path.name)

            # дешёвая проверка БЕЗ чтения файла: размер на диске vs журнал
            size = path.stat().st_size
            cur.execute(FILE_LOG_GET, (path.name,))
            logged = cur.fetchone()
            if logged and logged[0] == size:            # файл не менялся
                continue                                #   -> даже не открываем
            if logged and size < logged[0]:             # файл УМЕНЬШИЛСЯ
                print(f"[error]    {path.name}: shrank {logged[0]} -> {size} bytes, replaced? -> skipped")
                continue

            df = pd.read_csv(path, dtype=str, keep_default_na=False)

            if list(df.columns) != columns:
                print(f"[warn]     {path.name}: unexpected columns {list(df.columns)} -> skipped")
                continue

            cur.execute(count_sql, (path.name,))
            before = cur.fetchone()[0]
            if len(df) < before:                        # строк меньше, чем уже загружено
                print(f"[error]    {path.name}: {len(df)} rows in file < {before} in raw, replaced? -> skipped")
                continue

            if len(df) > before:                        # есть новые строки -> только их
                rows = []
                for i, r in df.iloc[before:].iterrows():
                    values = [r[c] for c in columns]
                    rows.append(tuple([path.name, i + 1] + values))

                cur.executemany(insert_sql, rows)
                cur.execute(count_sql, (path.name,))
                inserted = cur.fetchone()[0] - before
                print(f"[raw]      {path.name}: read={len(df)} new={len(rows)} inserted={inserted} skipped={len(rows) - inserted}")

            cur.execute(FILE_LOG_PUT, (path.name, size, len(df)))   # запомнить размер

    for path in sorted(LANDING.glob("*.csv")):
        if path.name not in known:
            print(f"[warn]     {path.name}: unknown file type -> skipped")

    # --- 2. TRANSFORM: SQL-файлы по порядку ---------------------------------
    stg_before = {}
    for t in STAGING_TABLES:                             # запомнить счётчики ДО
        cur.execute(f"SELECT count(*) FROM {t}")
        stg_before[t] = cur.fetchone()[0]

    for sql_file in TRANSFORMS:
        cur.execute(sql_file.read_text())
        print(f"[sql]      {sql_file.name}: ok")

    for t in STAGING_TABLES:                             # и сравнить ПОСЛЕ
        cur.execute(f"SELECT count(*) FROM {t}")
        diff = cur.fetchone()[0] - stg_before[t]
        if diff:
            print(f"[staging]  {t}: inserted={diff}")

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
