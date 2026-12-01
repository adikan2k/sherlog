---
id: incident-2017-12-items-as-orders
kind: incident
title: An orders report counted items instead of orders
valid_from: 2017-12-08
valid_to:
simulated: true
---
SIMULATED incident write-up, invented for this project: nothing here happened at Olist.
In early December 2017 a new version of a weekly orders report counted item rows instead
of orders, so the number rose by the average basket size overnight. Nothing changed in
the business. commercial-analytics put the old counting rule back and now publishes a new
definition version before any change to how a metric counts.
