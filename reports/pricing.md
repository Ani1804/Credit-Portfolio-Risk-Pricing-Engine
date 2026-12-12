# Pricing, RAROC and approval policy

Costs: funding 4.5%, operating 2.0%, hurdle 12% on Basel capital. Break-even APR solved per loan with a Brent root finder.

**Headline:** approving only loans whose Lending Club APR covers our break-even APR (29% of the 2015 book) changes realised risk-adjusted return (RAROC) from -13.2% (approve everything Lending Club approved) to **-10.2%**, an improvement of +3.0 pp (+22% relative to the size of the base figure).

71% of loans are priced below our break-even APR (mean gap +133 bp).

| Grade | Loans | LC APR | Break-even APR | Gap (bp) | Underpriced | Expected RAROC |
|---|---|---|---|---|---|---|
| A | 10,469 | 6.91% | 10.38% | +347 | 100% | -13.5% |
| B | 13,769 | 10.03% | 11.94% | +191 | 86% | -0.3% |
| C | 11,750 | 13.23% | 13.78% | +54 | 55% | 9.6% |
| D | 4,861 | 16.63% | 15.11% | -152 | 25% | 22.9% |
| E | 1,370 | 19.10% | 16.56% | -254 | 19% | 28.1% |
| F | 200 | 23.55% | 17.64% | -591 | 6% | 48.7% |
| G | 35 | 26.79% | 17.43% | -936 | 0% | 69.5% |

| Policy | Loans | Realised profit | Realised RAROC | Default rate |
|---|---|---|---|---|
| Approve all (LC) | 42,454 | -12,034,370 | -13.2% | 14.8% |
| APR >= break-even (ours) | 12,130 | -2,523,105 | -10.2% | 19.6% |
| PD <= 26.4% (profit-max cutoff) | 39,752 | -9,865,132 | -11.6% | 13.6% |

![apr](figures/pricing_apr_by_grade.png)
![frontier](figures/pricing_frontier.png)
