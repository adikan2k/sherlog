---
id: table-ontime
kind: table_note
title: The ontime table and the flight_facts view
valid_from: 2022-01-01
valid_to:
simulated: false
---
ontime holds one row per scheduled flight by a reporting airline, from the Bureau of
Transportation Statistics' Reporting Carrier On-Time Performance table, landed one day at a
time by the replay. A cancelled flight stays in the table with Cancelled = 1. ArrDel15 is 1
when a flight arrived 15 minutes or more late and is empty for cancelled and diverted flights.
flight_facts adds the four dimensions: airline, origin_region, departure_time and distance.
Source: the table's field list, https://www.transtats.bts.gov/Fields.asp?gnoyr_VQ=FGJ
