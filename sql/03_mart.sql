-- upsert почасовых агрегатов; пересчитываем только от watermark и новее
INSERT INTO mart.kiln_hourly
       (hour, kiln, readings, avg_temp_c, min_temp_c, max_temp_c, avg_kg_h, updated_at)
SELECT date_trunc('hour', ts)  AS hour,
       kiln,
       count(*)                AS readings,
       round(avg(temp_c), 1),
       min(temp_c),
       max(temp_c),
       round(avg(kg_h), 1),
       now()
FROM staging.kiln_readings
-- watermark: самый поздний час в mart (если mart пуст - считаем всё)
-- lookback 24 h: опоздавшие строки (буфер контроллера до 24 ч) пересчитают свои часы
WHERE ts >= (SELECT coalesce(max(hour), '-infinity') FROM mart.kiln_hourly) - interval '24 hours'
GROUP BY 1, 2
ON CONFLICT (hour, kiln) DO UPDATE SET     -- строка за этот час уже есть -> обновить
    readings   = EXCLUDED.readings,
    avg_temp_c = EXCLUDED.avg_temp_c,
    min_temp_c = EXCLUDED.min_temp_c,
    max_temp_c = EXCLUDED.max_temp_c,
    avg_kg_h   = EXCLUDED.avg_kg_h,
    updated_at = EXCLUDED.updated_at;
