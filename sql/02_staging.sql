-- 1) классификация: каждая строка raw -> годная (reason NULL) или брак с причиной
--    DROP + CREATE: SELECT * раскрывается при создании view,
--    после миграции raw набор колонок другой -> REPLACE не сработает
DROP VIEW IF EXISTS staging.v_classified;
CREATE VIEW staging.v_classified AS
WITH r AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY ts, kiln
                              ORDER BY source_file, row_num) AS dup_rank
    FROM raw.kiln_readings
)
SELECT *,
    CASE
        WHEN NOT pg_input_is_valid(ts, 'timestamptz')       THEN 'bad_ts'
        WHEN kiln NOT IN ('K1', 'K2', 'K3', 'K4')           THEN 'unknown_kiln'
        WHEN temp_c = ''                                    THEN 'missing_temp'
        WHEN NOT pg_input_is_valid(temp_c, 'numeric')       THEN 'bad_temp'
        WHEN temp_c::numeric <= 0                           THEN 'zero_temp'
        WHEN NOT pg_input_is_valid(o2_pct, 'numeric')
          OR NOT pg_input_is_valid(kg_h, 'numeric')
          OR (feeder_hz IS NOT NULL AND NOT pg_input_is_valid(feeder_hz, 'numeric'))
          OR (gas_m3h   IS NOT NULL AND NOT pg_input_is_valid(gas_m3h,   'numeric'))
                                                            THEN 'bad_other'
        WHEN dup_rank > 1                                   THEN 'duplicate'
        ELSE NULL
    END AS reason
FROM r;

-- 2) годные -> staging (с типами); повторный запуск ничего не задвоит
--    feeder_hz / gas_m3h: у строк v1 будет NULL ("датчика не было")
INSERT INTO staging.kiln_readings
       (ts, kiln, temp_c, o2_pct, kg_h, feeder_hz, gas_m3h, source_file, row_num)
SELECT ts::timestamptz, kiln, temp_c::numeric, o2_pct::numeric, kg_h::numeric,
       feeder_hz::numeric, gas_m3h::numeric,
       source_file, row_num
FROM staging.v_classified
WHERE reason IS NULL
ON CONFLICT (ts, kiln) DO NOTHING;

-- 3) брак -> rejects с причиной
INSERT INTO staging.rejects (source_file, row_num, reason)
SELECT source_file, row_num, reason
FROM staging.v_classified
WHERE reason IS NOT NULL
ON CONFLICT (source_file, row_num) DO NOTHING;
