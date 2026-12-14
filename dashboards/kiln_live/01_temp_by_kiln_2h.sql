-- Card: Live: temp by kiln (2h). Line, breakout kiln, Unpin from zero,
-- goal line 1380 'Alarm low'. Dashboard auto-refresh 1 min.
SELECT date_trunc('minute', ts) AS minute,
       kiln,
       round(avg(temp_c), 1)     AS temp_c
FROM staging.kiln_readings
WHERE ts > now() - interval '2 hours'
GROUP BY 1, 2
ORDER BY 1;
