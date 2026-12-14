-- Дыры в живых данных за 24 часа: промежутки между тиками > 1 минуты.
-- Генератор пишет каждые 10 с; дыра = Docker/Mac не работал или генератор падал.
WITH ticks AS (
    SELECT DISTINCT ts
    FROM staging.kiln_readings
    WHERE source_file LIKE 'kiln_readings_v2%'
      AND ts > now() - interval '24 hours'
), g AS (
    SELECT ts,
           ts - lag(ts) OVER (ORDER BY ts) AS gap   -- минус предыдущий тик
    FROM ticks
)
SELECT ts - gap AS gap_start, ts AS gap_end, gap
FROM g
WHERE gap > interval '1 minute'
ORDER BY gap_start;
