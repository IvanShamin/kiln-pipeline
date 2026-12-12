from pathlib import Path

import pandas as pd
import psycopg

LANDING = Path("/data/landing")

# ON CONFLICT DO NOTHING: если (source_file, row_num) уже есть - тихо пропустить
INSERT_SQL = """
    INSERT INTO raw.kiln_readings (source_file, row_num, ts, kiln, temp_c, o2_pct, kg_h)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (source_file, row_num) DO NOTHING
"""

COUNT_SQL = "SELECT count(*) FROM raw.kiln_readings WHERE source_file = %s"

# connect() без параметров: psycopg сам берёт PGHOST, PGUSER... из env
with psycopg.connect() as conn:

    for path in sorted(LANDING.glob("*.csv")):        # для КАЖДОГО csv-файла:
        # dtype=str: всё читаем как текст; keep_default_na=False: пустое = "", а не NaN
        df = pd.read_csv(path, dtype=str, keep_default_na=False)

        rows = []
        for i, r in df.iterrows():                      #   для КАЖДОЙ строки файла:
            row_num = i + 1                             #     i считается с 0, а строки - с 1
            rows.append((path.name, row_num,
                         r["ts"], r["kiln"], r["temp_c"], r["o2_pct"], r["kg_h"]))

        with conn.cursor() as cur:
            cur.execute(COUNT_SQL, (path.name,))
            before = cur.fetchone()[0]                  #   сколько было до

            cur.executemany(INSERT_SQL, rows)           #   вставить все строки

            cur.execute(COUNT_SQL, (path.name,))
            after = cur.fetchone()[0]                   #   сколько стало после

        inserted = after - before
        print(f"{path.name}: read={len(df)} inserted={inserted} skipped={len(df) - inserted}")

# выход из "with psycopg.connect()" без ошибок = COMMIT; с ошибкой = ROLLBACK
