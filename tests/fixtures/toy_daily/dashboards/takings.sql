-- SIMULATED dashboard query for takings (toy, daily)
SELECT CAST(sold_at AS DATE) AS day,
       CAST(SUM(amount) AS DOUBLE) AS value
FROM sales
WHERE CAST(sold_at AS DATE) >= {start} AND CAST(sold_at AS DATE) < {end}
GROUP BY 1
ORDER BY 1
