---
id: incident-2017-04-duplicate-order-load
kind: incident
title: Orders double-counted after a re-run load
valid_from: 2017-04-14
valid_to:
simulated: true
---
SIMULATED incident write-up, invented for this project: nothing here happened at Olist.
On 11 April 2017 the load_orders job failed half way and was re-run without clearing the
first attempt. Every order placed on 10 April appeared twice, and the orders metric for
that week jumped. The data checks found duplicate order_ids. data-platform removed the
duplicates and made the load replace a day instead of appending to it.
