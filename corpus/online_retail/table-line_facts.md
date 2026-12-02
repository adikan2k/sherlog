---
id: table-line_facts
kind: table_note
title: The line_facts view
valid_from: 
valid_to: 
simulated: false
---
A view with one row per sale line: a line of an all-digit invoice with a quantity and a
unit price above 0. The revenue metric reads from it. line_value is quantity times unit
price, in pounds. Each line carries its invoice's date (invoiced_on) and the same four
dimensions as invoice_facts: market, customer_type, basket_value and basket_size.
Postage lines on a sale invoice are sale lines, so revenue (version 1) includes postage,
about 2.6% of the total. Cancellations are not in this view: revenue is gross of returns.
