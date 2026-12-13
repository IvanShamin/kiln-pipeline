-- Card: Output by kiln, t/day. Line, breakout = kiln.
-- Divides by CALENDAR days (not days with data): shutdown days have no rows,
-- so they must stay in the denominator. Current month is not cut off.
WITH last AS (
    SELECT max(day) + 1 AS end_excl
    FROM mart.kiln_daily
),
m AS (
    SELECT date_trunc('month', day)::date AS month,
           kiln,
           sum(output_kg) AS kg
    FROM mart.kiln_daily
    WHERE day >= '2024-01-01'
    GROUP BY 1, 2
)
SELECT month,
       kiln,
       round(kg / 1000.0
             / (least((month + interval '1 month')::date, end_excl) - month)
       , 1) AS t_per_day
FROM m CROSS JOIN last
ORDER BY 1, 2;
