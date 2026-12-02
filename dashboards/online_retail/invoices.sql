-- SIMULATED dashboard query for invoices: the saved query behind the "invoices_weekly"
-- BI dashboard. Written straight from the raw table, the way an analyst would.
SELECT CAST(date_trunc('week', invoiced_on) AS DATE) AS week_start,
       CAST(COUNT(*) AS DOUBLE) AS value
FROM (
  SELECT "InvoiceNo", MIN(CAST("InvoiceDate" AS DATE)) AS invoiced_on
  FROM invoice_lines
  WHERE regexp_matches("InvoiceNo", '^[0-9]+$') AND "Quantity" > 0 AND "UnitPrice" > 0
  GROUP BY 1
) sale_invoices
WHERE invoiced_on >= {start}
  AND invoiced_on < {end}
GROUP BY 1
ORDER BY 1
