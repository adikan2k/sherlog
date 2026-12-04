-- SIMULATED dashboard query for revenue: the saved query behind "revenue_weekly".
SELECT CAST(date_trunc('week', CAST(o.order_purchase_timestamp AS DATE)) AS DATE) AS week_start,
       CAST(SUM(i.price + i.freight_value) AS DOUBLE) AS value
FROM order_items i
JOIN orders o USING (order_id)
WHERE o.order_status NOT IN ('canceled', 'unavailable')
  AND CAST(o.order_purchase_timestamp AS DATE) >= {start}
  AND CAST(o.order_purchase_timestamp AS DATE) < {end}
GROUP BY 1
ORDER BY 1
