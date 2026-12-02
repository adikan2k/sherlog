# Backtest on clean data: online_retail

| metric | period | judgeable weeks | flagged (band, checks) | share | flagged with scan (B1+) | share |
|---|---|---|---|---|---|---|
| invoices | steady (January to August 2011) | 15 | 1 | 6.7% | 3 | 20.0% |
| invoices | autumn rise (September to November 2011) | 13 | 2 | 15.4% | 3 | 23.1% |
| revenue | steady (January to August 2011) | 15 | 1 | 6.7% | 3 | 20.0% |
| revenue | autumn rise (September to November 2011) | 13 | 2 | 15.4% | 4 | 30.8% |
| cancellation_rate | steady (January to August 2011) | 15 | 3 | 20.0% | 3 | 20.0% |
| cancellation_rate | autumn rise (September to November 2011) | 13 | 1 | 7.7% | 3 | 23.1% |

Weeks inside real-event windows (not counted above):

| metric | week | event | verdict | failed checks |
|---|---|---|---|---|
| invoices | 2011-04-25 | Easter, the royal wedding and the early May bank holiday | moved | completeness |
| invoices | 2011-05-02 | Easter, the royal wedding and the early May bank holiday | no_real_change | completeness |
| invoices | 2011-05-30 | spring bank holiday | moved | completeness |
| invoices | 2011-08-29 | summer bank holiday | no_real_change | completeness |
| revenue | 2011-04-25 | Easter, the royal wedding and the early May bank holiday | no_real_change | completeness |
| revenue | 2011-05-02 | Easter, the royal wedding and the early May bank holiday | no_real_change | completeness |
| revenue | 2011-05-30 | spring bank holiday | no_real_change | completeness |
| revenue | 2011-08-29 | summer bank holiday | no_real_change | completeness |
| cancellation_rate | 2011-04-25 | Easter, the royal wedding and the early May bank holiday | no_real_change | completeness |
| cancellation_rate | 2011-05-02 | Easter, the royal wedding and the early May bank holiday | no_real_change | completeness |
| cancellation_rate | 2011-05-30 | spring bank holiday | no_real_change | completeness |
| cancellation_rate | 2011-08-29 | summer bank holiday | no_real_change | completeness |
