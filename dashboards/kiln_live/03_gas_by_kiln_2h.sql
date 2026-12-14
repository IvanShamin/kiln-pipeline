-- Card: Live: gas by kiln (2h). Line, breakout kiln, Unpin from zero.
-- Burner trip = gas halves for ~3 min; temp drops ~100 °C on card 01.
SELECT date_trunc('minute', ts) AS minute,
       kiln,
       round(avg(gas_m3h), 1)    AS gas_m3h
FROM staging.kiln_readings
WHERE ts > now() - interval '2 hours'
  AND gas_m3h IS NOT NULL
GROUP BY 1, 2
ORDER BY 1;
