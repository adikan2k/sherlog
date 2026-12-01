---
id: incident-2018-01-partial-day
kind: incident
title: Orders load ran at noon and missed half a day
valid_from: 2018-01-19
valid_to:
simulated: true
---
SIMULATED incident write-up, invented for this project: nothing here happened at Olist.
On 16 January 2018 the load_orders job was moved to run at noon by mistake. The day's
afternoon and evening orders were missing until the next run, and the time-of-day check
showed no orders after midday. data-platform moved the job back to run after midnight
and back-filled the day.
