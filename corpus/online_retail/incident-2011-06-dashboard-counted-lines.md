---
id: incident-2011-06-dashboard-counted-lines
kind: incident
title: The invoices dashboard counted lines, not invoices
valid_from: 2011-06-24
valid_to: 
simulated: true
---
SIMULATED incident write-up, invented for this project: nothing here happened at the retailer.
On 20 June 2011 an edit to the invoices_weekly dashboard removed the step that groups
lines into invoices, so each invoice was counted once per line and the weekly figure rose
about twentyfold. The official metric did not move, and the reconcile check showed the
gap. bi-analytics restored the grouping.
