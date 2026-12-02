# Claim test on clean data: online_retail

Weeks counted: clean weeks with at least one harmless business entry in the window.

| metric | period | rows judged | k=2 | k=2.5 | k=3 | k=3.5 | k=4 | k=4.5 | k=5 | k=5.5 | k=6 | k=6.5 | k=7 | k=7.5 | k=8 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| invoices | steady (January to August 2011) | 15 | 33.3% | 20.0% | 13.3% | 6.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| invoices | autumn rise (September to November 2011) | 13 | 69.2% | 23.1% | 15.4% | 15.4% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| revenue | steady (January to August 2011) | 15 | 60.0% | 26.7% | 20.0% | 13.3% | 6.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| revenue | autumn rise (September to November 2011) | 13 | 61.5% | 46.2% | 30.8% | 30.8% | 30.8% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| cancellation_rate | steady (January to August 2011) | 15 | 40.0% | 26.7% | 26.7% | 13.3% | 13.3% | 6.7% | 6.7% | 6.7% | 6.7% | 6.7% | 0.0% | 0.0% | 0.0% |
| cancellation_rate | autumn rise (September to November 2011) | 13 | 46.2% | 38.5% | 15.4% | 15.4% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Chosen claim_k per metric (the entry read right; None = off): {'invoices': 4.0, 'revenue': 4.5, 'cancellation_rate': 4.5}

Worst case, for comparison (any segment of the named dimension):

| metric | period | rows judged | k=2 | k=2.5 | k=3 | k=3.5 | k=4 | k=4.5 | k=5 | k=5.5 | k=6 | k=6.5 | k=7 | k=7.5 | k=8 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| invoices | steady (January to August 2011) | 15 | 73.3% | 60.0% | 33.3% | 26.7% | 26.7% | 13.3% | 13.3% | 6.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| invoices | autumn rise (September to November 2011) | 13 | 76.9% | 53.8% | 38.5% | 30.8% | 15.4% | 15.4% | 7.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| revenue | steady (January to August 2011) | 15 | 73.3% | 46.7% | 46.7% | 40.0% | 33.3% | 20.0% | 20.0% | 6.7% | 6.7% | 6.7% | 0.0% | 0.0% | 0.0% |
| revenue | autumn rise (September to November 2011) | 13 | 84.6% | 69.2% | 69.2% | 53.8% | 53.8% | 38.5% | 30.8% | 23.1% | 23.1% | 23.1% | 23.1% | 23.1% | 23.1% |
| cancellation_rate | steady (January to August 2011) | 15 | 66.7% | 46.7% | 26.7% | 20.0% | 13.3% | 6.7% | 6.7% | 6.7% | 6.7% | 6.7% | 0.0% | 0.0% | 0.0% |
| cancellation_rate | autumn rise (September to November 2011) | 13 | 61.5% | 46.2% | 23.1% | 23.1% | 15.4% | 7.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Worst-case k: {'invoices': 5.5, 'revenue': None, 'cancellation_rate': 4.5}
