-- FULL REFRESH: витрины маленькие -> каждый раз пересобираем целиком.
-- DELETE (не TRUNCATE): читатели до COMMIT видят старые данные, а не пустоту.

-- ===== выпуск по дням: legacy (до 2024) + мешки (с 2024) =====
DELETE FROM mart.kiln_daily;

INSERT INTO mart.kiln_daily
       (day, kiln, source, output_kg, bags, run_hours, downtime_min, avg_temp_c)
SELECT day, kiln, 'legacy', output_kg, NULL, run_hours, downtime_min, avg_temp_c
FROM staging.legacy_kiln_daily
UNION ALL
SELECT (filled_at AT TIME ZONE 'UTC')::date, kiln, 'bags',
       round(sum(weight_kg))::int, count(*), NULL, NULL, NULL
FROM staging.bags
GROUP BY 1, 2;

-- ===== качество по дням =====
DELETE FROM mart.quality_daily;

INSERT INTO mart.quality_daily
       (day, kiln, bags, samples, fail_pct, avg_color_de, pass_but_out_of_spec, fail_but_in_spec)
SELECT (b.filled_at AT TIME ZONE 'UTC')::date,
       b.kiln,
       count(*),                                            -- мешков
       count(l.bag_id),                                     -- проб (NULL не считается)
       round(100.0 * avg((NOT l.spec_ok)::int), 2),         -- avg игнорирует NULL
       round(avg(l.color_de), 2),
       count(*) FILTER (WHERE l.result = 'PASS' AND NOT l.spec_ok),
       count(*) FILTER (WHERE l.result = 'FAIL' AND l.spec_ok)
FROM staging.bags b
LEFT JOIN staging.lab_samples l USING (bag_id)              -- мешки без пробы тоже нужны
GROUP BY 1, 2;
