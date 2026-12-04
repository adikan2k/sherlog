-- SIMULATED dashboard query for avg_delivery_days: the saved query behind "avg_delivery_days_weekly".
SELECT CAST(date_trunc('week', CAST(order_delivered_customer_date AS DATE)) AS DATE) AS week_start,
       AVG((epoch(order_delivered_customer_date) - epoch(order_purchase_timestamp)) / 86400.0) AS value
FROM orders
WHERE order_status = 'delivered'
  AND order_delivered_customer_date IS NOT NULL
  AND CAST(order_delivered_customer_date AS DATE) >= {start}
  AND CAST(order_delivered_customer_date AS DATE) < {end}
GROUP BY 1
ORDER BY 1
