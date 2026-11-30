-- SIMULATED dashboard query for orders: the saved query behind the "orders_weekly"
-- BI dashboard. Written straight from the raw tables, the way an analyst would.
SELECT CAST(date_trunc('week', CAST(o.order_purchase_timestamp AS DATE)) AS DATE) AS week_start,
       CAST(COUNT(*) AS DOUBLE) AS value
FROM orders o
WHERE o.order_status NOT IN ('canceled', 'unavailable')
  AND CAST(o.order_purchase_timestamp AS DATE) >= {start}
  AND CAST(o.order_purchase_timestamp AS DATE) < {end}
GROUP BY 1
ORDER BY 1
