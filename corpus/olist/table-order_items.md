---
id: table-order_items
kind: table_note
title: The order_items table
valid_from:
valid_to:
simulated: false
---
One row per item in an order: 112,650 rows, keyed by order_id and order_item_id
(1, 2, 3... within an order). Each item names its product_id and seller_id, so one order
can hold items from several sellers. price and freight_value are in Brazilian reais, per
item. Date column: shipping_limit_date, the seller's deadline to hand the item to the
carrier. Revenue is built from this table: item price plus freight. Loaded by the
load_order_items pipeline (pipelines are simulated).
