---
id: table-sellers
kind: table_note
title: The sellers table
valid_from:
valid_to:
simulated: false
---
One row per seller on the marketplace: 3,095 rows, keyed by seller_id, with the seller's
zip code prefix, city and state. seller_state is a dimension of every metric: where the
seller is (23 states). The largest seller has under 2% of items, so a single seller is
too small to move a weekly metric on its own; seller is not a dimension for that reason.
