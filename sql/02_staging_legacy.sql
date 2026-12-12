-- классификация строк legacy
CREATE OR REPLACE VIEW staging.v_legacy_classified AS
WITH r AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY day, kiln
                              ORDER BY source_file, row_num) AS dup_rank
    FROM raw.legacy_kiln_daily
)
SELECT *,
    CASE
        -- дата строго дд.мм.гггг; разбор только явным шаблоном
        WHEN day !~ '^\d{2}\.\d{2}\.\d{4}$'                     THEN 'bad_day'
        WHEN kiln NOT IN ('K1', 'K2', 'K3', 'K4')               THEN 'unknown_kiln'
        WHEN NOT pg_input_is_valid(run_hours, 'numeric')
          OR NOT pg_input_is_valid(output_kg, 'integer')
          OR NOT pg_input_is_valid(downtime_min, 'integer')     THEN 'bad_number'
        -- пустая температура - брак ТОЛЬКО если печь работала
        WHEN avg_temp_c = '' AND run_hours::numeric > 0         THEN 'missing_temp'
        WHEN avg_temp_c <> ''
         AND NOT pg_input_is_valid(avg_temp_c, 'numeric')       THEN 'bad_temp'
        -- баланс суток: часы работы + простой = 1440 мин (+-2 мин на округление)
        WHEN abs(run_hours::numeric * 60 + downtime_min::int - 1440) > 2
                                                                THEN 'unbalanced_day'
        WHEN dup_rank > 1                                       THEN 'duplicate'
        ELSE NULL
    END AS reason
FROM r;

-- годные -> staging
INSERT INTO staging.legacy_kiln_daily
       (day, kiln, frit_code, run_hours, output_kg, avg_temp_c, downtime_min, source_file, row_num)
SELECT to_date(day, 'DD.MM.YYYY'), kiln, frit_code,
       run_hours::numeric, output_kg::int,
       NULLIF(avg_temp_c, '')::numeric,       -- '' -> NULL
       downtime_min::int, source_file, row_num
FROM staging.v_legacy_classified
WHERE reason IS NULL
ON CONFLICT (day, kiln) DO NOTHING;

-- брак -> общая таблица rejects
INSERT INTO staging.rejects (source_file, row_num, reason)
SELECT source_file, row_num, reason
FROM staging.v_legacy_classified
WHERE reason IS NOT NULL
ON CONFLICT (source_file, row_num) DO NOTHING;
