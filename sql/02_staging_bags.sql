-- ===== 1. МЕШКИ =====
CREATE OR REPLACE VIEW staging.v_bags_classified AS
WITH r AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY bag_id ORDER BY source_file, row_num) AS dup_rank
    FROM raw.bags
)
SELECT *,
    CASE
        WHEN bag_id !~ '^BB-\d{2}-\d{6}$'                     THEN 'bad_bag_id'
        WHEN kiln NOT IN ('K1', 'K2', 'K3', 'K4')             THEN 'unknown_kiln'
        WHEN NOT pg_input_is_valid(filled_at, 'timestamptz')  THEN 'bad_ts'
        WHEN NOT pg_input_is_valid(weight_kg, 'numeric')      THEN 'bad_weight'
        WHEN weight_kg::numeric NOT BETWEEN 900 AND 1100      THEN 'bad_weight'
        WHEN dup_rank > 1                                     THEN 'duplicate'
    END AS reason
FROM r;

INSERT INTO staging.bags (bag_id, kiln, frit_code, filled_at, weight_kg, source_file, row_num)
SELECT bag_id, kiln, frit_code, filled_at::timestamptz, weight_kg::numeric, source_file, row_num
FROM staging.v_bags_classified
WHERE reason IS NULL
ON CONFLICT (bag_id) DO NOTHING;

INSERT INTO staging.rejects (source_file, row_num, reason)
SELECT source_file, row_num, reason FROM staging.v_bags_classified
WHERE reason IS NOT NULL
ON CONFLICT (source_file, row_num) DO NOTHING;

-- ===== 2. ПРОБЫ (после мешков!) =====
CREATE OR REPLACE VIEW staging.v_lab_classified AS
WITH r AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY bag_id ORDER BY source_file, row_num) AS dup_rank
    FROM raw.lab_samples
)
SELECT *,
    CASE
        WHEN NOT pg_input_is_valid(sampled_at, 'timestamptz')    THEN 'bad_ts'
        WHEN NOT (pg_input_is_valid(moisture_pct, 'numeric')
              AND pg_input_is_valid(d50_um, 'numeric')
              AND pg_input_is_valid(color_de, 'numeric')
              AND pg_input_is_valid(viscosity_s, 'numeric'))     THEN 'bad_number'
        WHEN result NOT IN ('PASS', 'FAIL')                      THEN 'bad_result'
        WHEN NOT EXISTS (SELECT 1 FROM staging.bags b
                         WHERE b.bag_id = r.bag_id)              THEN 'orphan_sample'
        WHEN dup_rank > 1                                        THEN 'duplicate'
    END AS reason
FROM r;

INSERT INTO staging.lab_samples
       (bag_id, sampled_at, moisture_pct, d50_um, color_de, viscosity_s, result, spec_ok, source_file, row_num)
SELECT bag_id, sampled_at::timestamptz,
       moisture_pct::numeric, d50_um::numeric, color_de::numeric, viscosity_s::numeric,
       result,
       -- нормы (выдуманные): пересчитываем сами, не верим на слово
       (moisture_pct::numeric <= 0.5
        AND d50_um::numeric BETWEEN 9 AND 15
        AND color_de::numeric <= 1.5
        AND viscosity_s::numeric BETWEEN 35 AND 55),
       source_file, row_num
FROM staging.v_lab_classified
WHERE reason IS NULL
ON CONFLICT (bag_id) DO NOTHING;

INSERT INTO staging.rejects (source_file, row_num, reason)
SELECT source_file, row_num, reason FROM staging.v_lab_classified
WHERE reason IS NOT NULL
ON CONFLICT (source_file, row_num) DO NOTHING;
