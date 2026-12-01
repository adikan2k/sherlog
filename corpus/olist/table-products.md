---
id: table-products
kind: table_note
title: The products table
valid_from:
valid_to:
simulated: false
---
One row per product: 32,951 rows, keyed by product_id. product_category_name is in
Portuguese; the category_names table translates it. 610 products have no category: the
metric views show them as "(missing)". The table also gives the product's photo count,
weight and dimensions. An order's category, for the order-level view, is the category of
its first item.
