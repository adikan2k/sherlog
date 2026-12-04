-- SIMULATED dashboard query for late_rate: the saved query behind "late_rate_weekly".
SELECT CAST(date_trunc('week', CAST(order_delivered_customer_date AS DATE)) AS DATE) AS week_start,
       AVG(CASE WHEN CAST(order_delivered_customer_date AS DATE)
                     > CAST(order_estimated_delivery_date AS DATE) THEN 1.0 ELSE 0.0 END) AS value
FROM orders
WHERE order_status = 'delivered'
  AND order_delivered_customer_date IS NOT NULL
  AND CAST(order_delivered_customer_date AS DATE) >= {start}
  AND CAST(order_delivered_customer_date AS DATE) < {end}
GROUP BY 1
ORDER BY 1
