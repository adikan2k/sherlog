---
id: table-order_payments
kind: table_note
title: The order_payments table
valid_from:
valid_to:
simulated: false
---
One row per payment of an order: 103,886 rows, keyed by order_id and payment_sequential.
An order paid in two ways (a voucher and a card, say) has two rows. payment_type is one
of credit_card, boleto, voucher, debit_card or not_defined; payment_value is in reais.
The table has no date column of its own: a payment belongs to its order's purchase date.
Joining it to order_items repeats each item once per payment, so a sum over that join
counts multi-payment orders more than once. Loaded by the load_order_payments pipeline
(pipelines are simulated).
