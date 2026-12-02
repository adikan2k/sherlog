---
id: incident-2011-03-prices-in-pence
kind: incident
title: Unit prices arrived in pence for a day
valid_from: 2011-03-25
valid_to: 
simulated: true
---
SIMULATED incident write-up, invented for this project: nothing here happened at the retailer.
On 22 March 2011 an export change at the order system sent UnitPrice in pence, not
pounds. Revenue for the day came out about a hundred times too large with no change in
invoices or quantities, and the units check flagged the day's median price. data-platform
restored the export format and reloaded the day.
