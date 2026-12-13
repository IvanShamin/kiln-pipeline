-- Card: Output by year (t). Bar, stacked, breakout = source.
-- legacy (2016-2023) + bags (2024+); seam 2023/2024 reconciled (~0.3% diff).
SELECT date_trunc('year', day)::date AS year,
       source,
       round(sum(output_kg) / 1000.0) AS output_t
FROM mart.kiln_daily
GROUP BY 1, 2
ORDER BY 1;
