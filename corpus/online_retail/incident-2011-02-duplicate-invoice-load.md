---
id: incident-2011-02-duplicate-invoice-load
kind: incident
title: Invoice lines loaded twice after a retried job
valid_from: 2011-02-18
valid_to: 
simulated: true
---
SIMULATED incident write-up, invented for this project: nothing here happened at the retailer.
On 15 February 2011 the load_invoice_lines job timed out and was retried without clearing
its staging area, so that day's invoice lines were loaded twice. Revenue for the day
doubled while the number of invoices did not change, and the duplicates check found
repeated line_id values. data-platform removed the second copy and made the job clear its
staging area before each run.
