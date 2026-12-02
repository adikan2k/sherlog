-- SIMULATED dashboard query for late_share (toy, daily)
SELECT CAST(sold_at AS DATE) AS day,
       CAST(AVG(CASE WHEN late THEN 1.0 ELSE 0.0 END) AS DOUBLE) AS value
FROM sales
WHERE CAST(sold_at AS DATE) >= {start} AND CAST(sold_at AS DATE) < {end}
GROUP BY 1
ORDER BY 1
