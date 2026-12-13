-- Card: Fail % by kiln, monthly. Line, breakout = kiln.
-- Weighted by number of samples (not avg of daily %).
-- Rate metric: does NOT show shutdowns (no samples -> no rows). See card 02.
SELECT date_trunc('month', day)::date AS month,
       kiln,
       round(sum(fail_pct * samples) / nullif(sum(samples), 0), 2) AS fail_pct
FROM mart.quality_daily
GROUP BY 1, 2
ORDER BY 1, 2;
