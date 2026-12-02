---
id: table-invoice_facts
kind: table_note
title: The invoice_facts view
valid_from: 
valid_to: 
simulated: false
---
A view with one row per invoice (25,900) and every dimension as a column. The invoices
and cancellation-rate metrics read from it. invoiced_on is the invoice date. kind is
sale (an all-digit invoice with at least one line whose quantity and price are above 0),
cancellation (a C invoice; 3,836 of them) or other (the three A invoices and about 2,100
all-digit invoices with no sale line). is_cancellation is 1 for a cancellation.
Dimensions: market (United Kingdom, Europe, Rest of world, from the invoice's country);
customer_type (registered or guest); basket_value (the invoice's goods value in pounds,
as an absolute amount: 0-100, 100-250, 250-500, 500+); basket_size (its number of lines:
1-5, 6-20, 21-50, 51+). The United Kingdom has about nine sale invoices in ten.
A cancellation is dated when the credit note was raised, not when the goods were sold.
