---
id: incident-2017-10-truncated-items
kind: incident
title: Item load stopped at a row limit
valid_from: 2017-10-13
valid_to:
simulated: true
---
SIMULATED incident write-up, invented for this project: nothing here happened at Olist.
On 9 October 2017 the load_order_items job hit a row limit set during a migration and
stopped early, so items placed late that day were missing. Revenue for the week dipped,
but only for items: orders were complete. The row-count check on order_items failed that
day. catalog-data removed the limit and back-filled the day.
