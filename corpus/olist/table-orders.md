---
id: table-orders
kind: table_note
title: The orders table
valid_from:
valid_to:
simulated: false
---
One row per order: 99,441 rows, keyed by order_id. Each order belongs to one customer_id.
Date columns: order_purchase_timestamp (when the customer placed it), order_approved_at,
order_delivered_carrier_date, order_delivered_customer_date and
order_estimated_delivery_date (the date promised to the customer).
Known gaps: order_status is the status when the data was published, not the status in the
week itself. The dataset spells cancelled orders "canceled". Orders that never arrived
have no order_delivered_customer_date. Daily orders fall away from 2018-08-22, where the
published data ends. Loaded by the load_orders pipeline (pipelines are simulated).
