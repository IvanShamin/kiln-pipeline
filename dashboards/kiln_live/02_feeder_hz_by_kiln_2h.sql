-- Card: Live: feeder Hz by kiln (2h). Line, breakout kiln, Unpin from zero.
-- IS NOT NULL: v1 rows (before generator v2) have no feeder sensor.
SELECT date_trunc('minute', ts) AS minute,
       kiln,
       round(avg(feeder_hz), 1)  AS feeder_hz
FROM staging.kiln_readings
WHERE ts > now() - interval '2 hours'
  AND feeder_hz IS NOT NULL
GROUP BY 1, 2
ORDER BY 1;
