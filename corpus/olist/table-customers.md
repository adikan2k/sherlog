---
id: table-customers
kind: table_note
title: The customers table
valid_from:
valid_to:
simulated: false
---
One row per customer_id: 99,441 rows, one for each order. A person who orders twice gets
two customer_ids; customer_unique_id identifies the person. Columns give the customer's
zip code prefix, city and state. customer_state is a dimension of every metric: where the
customer lives (27 states). The zip code prefix is text, not a number.
