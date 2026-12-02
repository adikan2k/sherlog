-- SIMULATED dashboard query for cancellation_rate: the saved query behind
-- "cancellation_rate_weekly". Cancellations (C...) over sale and cancellation invoices.
SELECT CAST(date_trunc('week', invoiced_on) AS DATE) AS week_start,
       AVG(CASE WHEN is_cancellation THEN 1.0 ELSE 0.0 END) AS value
FROM (
  SELECT "InvoiceNo",
         MIN(CAST("InvoiceDate" AS DATE)) AS invoiced_on,
         "InvoiceNo" LIKE 'C%' AS is_cancellation,
         SUM(CASE WHEN "Quantity" > 0 AND "UnitPrice" > 0 THEN 1 ELSE 0 END) AS sale_lines
  FROM invoice_lines
  GROUP BY "InvoiceNo"
) invoices
WHERE (is_cancellation OR (regexp_matches("InvoiceNo", '^[0-9]+$') AND sale_lines > 0))
  AND invoiced_on >= {start}
  AND invoiced_on < {end}
GROUP BY 1
ORDER BY 1
