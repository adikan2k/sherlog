# Contribution test on clean data: online_retail

| metric | period | rows judged | k=2 | k=2.5 | k=3 | k=3.5 | k=4 | k=4.5 | k=5 | k=5.5 | k=6 | k=6.5 | k=7 | k=7.5 | k=8 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| invoices | steady (January to August 2011) | 15 | 53.3% | 53.3% | 26.7% | 26.7% | 13.3% | 13.3% | 6.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| invoices | autumn rise (September to November 2011) | 13 | 76.9% | 53.8% | 46.2% | 23.1% | 23.1% | 23.1% | 7.7% | 7.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| revenue | steady (January to August 2011) | 15 | 73.3% | 46.7% | 46.7% | 33.3% | 20.0% | 6.7% | 6.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| revenue | autumn rise (September to November 2011) | 13 | 76.9% | 69.2% | 69.2% | 46.2% | 46.2% | 38.5% | 23.1% | 23.1% | 23.1% | 23.1% | 15.4% | 15.4% | 15.4% |
| cancellation_rate | steady (January to August 2011) | 15 | 53.3% | 46.7% | 26.7% | 20.0% | 20.0% | 13.3% | 13.3% | 13.3% | 13.3% | 13.3% | 6.7% | 6.7% | 0.0% |
| cancellation_rate | autumn rise (September to November 2011) | 13 | 46.2% | 30.8% | 23.1% | 23.1% | 15.4% | 7.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Chosen contrib_k per metric (smallest k within 10% in every period; None = off); write them into semantic/<dataset>/metrics.yaml: {'invoices': 5.0, 'revenue': None, 'cancellation_rate': 7.0}
