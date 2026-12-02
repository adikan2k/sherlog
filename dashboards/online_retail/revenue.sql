-- SIMULATED dashboard query for revenue: the saved query behind "revenue_weekly".
SELECT CAST(date_trunc('week', CAST("InvoiceDate" AS DATE)) AS DATE) AS week_start,
       CAST(SUM("Quantity" * "UnitPrice") AS DOUBLE) AS value
FROM invoice_lines
WHERE regexp_matches("InvoiceNo", '^[0-9]+$') AND "Quantity" > 0 AND "UnitPrice" > 0
  AND CAST("InvoiceDate" AS DATE) >= {start}
  AND CAST("InvoiceDate" AS DATE) < {end}
GROUP BY 1
ORDER BY 1
