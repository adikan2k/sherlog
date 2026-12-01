---
id: incident-2017-06-dashboard-join
kind: incident
title: Revenue dashboard counted multi-payment orders twice
valid_from: 2017-06-20
valid_to:
simulated: true
---
SIMULATED incident write-up, invented for this project: nothing here happened at Olist.
From 12 June 2017 the weekly revenue dashboard joined order_items to order_payments
before summing price and freight. Orders paid in two ways were counted twice, and the
dashboard ran a few percent above the official revenue number. The official definition
was never wrong; the dashboard query was. bi-analytics restored the old query.
