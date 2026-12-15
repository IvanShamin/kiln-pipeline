-- Сверка: сколько строк за час в staging vs сколько mart насчитал (readings).
-- Должно совпадать. Расхождение = mart не пересчитал опоздавшие строки.
SELECT s.hour, s.kiln,
       s.n          AS staging_rows,
       m.readings   AS mart_rows,
       s.n - coalesce(m.readings, 0) AS missing_in_mart
FROM (
    SELECT date_trunc('hour', ts) AS hour, kiln, count(*) AS n
    FROM staging.kiln_readings
    WHERE ts >= date_trunc('hour', now()) - interval '3 hours'
    GROUP BY 1, 2
) s
LEFT JOIN mart.kiln_hourly m USING (hour, kiln)
ORDER BY 1, 2;
