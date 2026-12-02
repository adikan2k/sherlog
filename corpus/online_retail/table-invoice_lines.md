---
id: table-invoice_lines
kind: table_note
title: The invoice_lines table
valid_from: 
valid_to: 
simulated: false
---
One row per line of an invoice: 541,909 rows, keyed by line_id (the row's position in the
published file; the file itself has no unique key, because an invoice can list the same
stock code twice). InvoiceNo is the invoice; a number starting with C is a cancellation
(a credit note with negative quantities) and three starting with A are bad-debt
adjustments. Date column: InvoiceDate, the moment the invoice was raised.
Known gaps: no rows from 24 December 2010 to 3 January 2011 (the Christmas closure), and
none on Saturdays. CustomerID is empty on about a quarter of rows (guest checkouts).
Stock codes with no digit are not goods: postage (POST, DOT), fees, discounts and manual
adjustments. About 2,500 rows have a unit price of 0. Amounts are in pounds.
Loaded by the load_invoice_lines pipeline (pipelines are simulated).
