---
id: table-order_facts
kind: table_note
title: The order_facts view
valid_from:
valid_to:
simulated: false
---
A view with one row per order and every dimension as a column. The orders, late-rate and
delivery-days metrics read from it. purchased_on is the purchase date; delivered_on the
delivery date. is_delivered is 1 for a delivered order with a delivery date; is_late is 1
when it arrived on a later calendar day than promised; delivery_days counts days, with
fractions, from purchase to delivery. An order takes its seller and category from its
first item and its payment type from its first payment: about 1.3% of orders have items
from more than one seller and 0.7% from more than one category. price_band is what the
order's goods cost without freight: 0-50, 50-100, 100-200 or 200+ reais. item_count is
the number of items.
