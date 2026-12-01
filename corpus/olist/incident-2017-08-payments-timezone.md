---
id: incident-2017-08-payments-timezone
kind: incident
title: Payment load moved to UTC and shifted late orders a day
valid_from: 2017-08-25
valid_to:
simulated: true
---
SIMULATED incident write-up, invented for this project: nothing here happened at Olist.
On 21 August 2017 the payments load started stamping rows in UTC instead of Brasilia
time. Orders paid late in the evening landed on the next day, so daily numbers moved
between days and the first and last days of each week looked odd. Weekly totals moved
only a little. payments-data switched the load back to local time.
