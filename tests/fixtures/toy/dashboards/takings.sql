-- SIMULATED dashboard query for takings (toy)
SELECT CAST(date_trunc('week', CAST(sold_at AS DATE)) AS DATE) AS week_start,
       CAST(SUM(amount) AS DOUBLE) AS value
FROM sales
WHERE CAST(sold_at AS DATE) >= {start} AND CAST(sold_at AS DATE) < {end}
GROUP BY 1
ORDER BY 1
