# Backtest on clean data: olist

| metric | period | judgeable weeks | flagged (band, checks) | share | flagged with scan (B1+) | share |
|---|---|---|---|---|---|---|
| orders | growth (2017) | 32 | 0 | 0.0% | 1 | 3.1% |
| orders | plateau (2018) | 16 | 0 | 0.0% | 2 | 12.5% |
| revenue | growth (2017) | 32 | 0 | 0.0% | 3 | 9.4% |
| revenue | plateau (2018) | 16 | 2 | 12.5% | 3 | 18.8% |
| late_rate | growth (2017) | 31 | 2 | 6.5% | 13 | 41.9% |
| late_rate | plateau (2018) | 16 | 3 | 18.8% | 3 | 18.8% |
| avg_delivery_days | growth (2017) | 31 | 2 | 6.5% | 3 | 9.7% |
| avg_delivery_days | plateau (2018) | 16 | 0 | 0.0% | 1 | 6.2% |

Weeks inside real-event windows (not counted above):

| metric | week | event | verdict | failed checks |
|---|---|---|---|---|
| orders | 2017-11-20 | Black Friday week and the week after | moved | none |
| orders | 2017-11-27 | Black Friday week and the week after | moved | none |
| orders | 2017-12-18 | Christmas and New Year | moved | none |
| orders | 2017-12-25 | Christmas and New Year | moved | none |
| orders | 2018-01-01 | Christmas and New Year | no_real_change | none |
| orders | 2018-01-08 | Christmas and New Year | no_real_change | none |
| orders | 2018-03-05 | March 2018 delivery crisis | no_real_change | none |
| orders | 2018-03-12 | March 2018 delivery crisis | no_real_change | none |
| orders | 2018-03-19 | March 2018 delivery crisis | no_real_change | none |
| orders | 2018-03-26 | March 2018 delivery crisis | no_real_change | none |
| orders | 2018-04-02 | March 2018 delivery crisis | no_real_change | none |
| orders | 2018-04-09 | March 2018 delivery crisis | no_real_change | none |
| orders | 2018-04-16 | March 2018 delivery crisis | no_real_change | none |
| orders | 2018-05-21 | truckers' strike and recovery | moved | none |
| orders | 2018-05-28 | truckers' strike and recovery | moved | none |
| orders | 2018-06-04 | truckers' strike and recovery | no_real_change | none |
| orders | 2018-06-11 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| orders | 2018-06-18 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| orders | 2018-06-25 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| orders | 2018-07-02 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| orders | 2018-07-09 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| revenue | 2017-11-20 | Black Friday week and the week after | moved | none |
| revenue | 2017-11-27 | Black Friday week and the week after | moved | none |
| revenue | 2017-12-18 | Christmas and New Year | moved | none |
| revenue | 2017-12-25 | Christmas and New Year | moved | none |
| revenue | 2018-01-01 | Christmas and New Year | no_real_change | none |
| revenue | 2018-01-08 | Christmas and New Year | no_real_change | none |
| revenue | 2018-03-05 | March 2018 delivery crisis | no_real_change | none |
| revenue | 2018-03-12 | March 2018 delivery crisis | no_real_change | none |
| revenue | 2018-03-19 | March 2018 delivery crisis | no_real_change | none |
| revenue | 2018-03-26 | March 2018 delivery crisis | no_real_change | none |
| revenue | 2018-04-02 | March 2018 delivery crisis | no_real_change | none |
| revenue | 2018-04-09 | March 2018 delivery crisis | no_real_change | none |
| revenue | 2018-04-16 | March 2018 delivery crisis | no_real_change | none |
| revenue | 2018-05-21 | truckers' strike and recovery | moved | none |
| revenue | 2018-05-28 | truckers' strike and recovery | moved | none |
| revenue | 2018-06-04 | truckers' strike and recovery | no_real_change | none |
| revenue | 2018-06-11 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| revenue | 2018-06-18 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| revenue | 2018-06-25 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| revenue | 2018-07-02 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| revenue | 2018-07-09 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| late_rate | 2017-11-20 | Black Friday week and the week after | no_real_change | none |
| late_rate | 2017-11-27 | Black Friday week and the week after | no_real_change | none |
| late_rate | 2017-12-18 | Christmas and New Year | moved | none |
| late_rate | 2017-12-25 | Christmas and New Year | moved | none |
| late_rate | 2018-01-01 | Christmas and New Year | moved | none |
| late_rate | 2018-01-08 | Christmas and New Year | no_real_change | none |
| late_rate | 2018-03-05 | March 2018 delivery crisis | no_real_change | none |
| late_rate | 2018-03-12 | March 2018 delivery crisis | no_real_change | none |
| late_rate | 2018-03-19 | March 2018 delivery crisis | moved | none |
| late_rate | 2018-03-26 | March 2018 delivery crisis | moved | none |
| late_rate | 2018-04-02 | March 2018 delivery crisis | no_real_change | none |
| late_rate | 2018-04-09 | March 2018 delivery crisis | no_real_change | none |
| late_rate | 2018-04-16 | March 2018 delivery crisis | no_real_change | none |
| late_rate | 2018-05-21 | truckers' strike and recovery | no_real_change | none |
| late_rate | 2018-05-28 | truckers' strike and recovery | no_real_change | none |
| late_rate | 2018-06-04 | truckers' strike and recovery | no_real_change | none |
| late_rate | 2018-06-11 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| late_rate | 2018-06-18 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| late_rate | 2018-06-25 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| late_rate | 2018-07-02 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| late_rate | 2018-07-09 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| avg_delivery_days | 2017-11-20 | Black Friday week and the week after | no_real_change | none |
| avg_delivery_days | 2017-11-27 | Black Friday week and the week after | no_real_change | none |
| avg_delivery_days | 2017-12-18 | Christmas and New Year | moved | none |
| avg_delivery_days | 2017-12-25 | Christmas and New Year | moved | none |
| avg_delivery_days | 2018-01-01 | Christmas and New Year | moved | none |
| avg_delivery_days | 2018-01-08 | Christmas and New Year | no_real_change | none |
| avg_delivery_days | 2018-03-05 | March 2018 delivery crisis | no_real_change | none |
| avg_delivery_days | 2018-03-12 | March 2018 delivery crisis | no_real_change | none |
| avg_delivery_days | 2018-03-19 | March 2018 delivery crisis | no_real_change | none |
| avg_delivery_days | 2018-03-26 | March 2018 delivery crisis | no_real_change | none |
| avg_delivery_days | 2018-04-02 | March 2018 delivery crisis | no_real_change | none |
| avg_delivery_days | 2018-04-09 | March 2018 delivery crisis | no_real_change | none |
| avg_delivery_days | 2018-04-16 | March 2018 delivery crisis | no_real_change | none |
| avg_delivery_days | 2018-05-21 | truckers' strike and recovery | no_real_change | none |
| avg_delivery_days | 2018-05-28 | truckers' strike and recovery | no_real_change | none |
| avg_delivery_days | 2018-06-04 | truckers' strike and recovery | no_real_change | none |
| avg_delivery_days | 2018-06-11 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| avg_delivery_days | 2018-06-18 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| avg_delivery_days | 2018-06-25 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| avg_delivery_days | 2018-07-02 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
| avg_delivery_days | 2018-07-09 | 2018 World Cup (weekly volume dips in early July) | no_real_change | none |
