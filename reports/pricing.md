# Pricing, RAROC and approval policy

Costs: funding 4.5%, operating 2.0%, hurdle 12% on Basel capital. Break-even APR solved per loan with a Brent root finder.

**Headline:** approving only loans whose Lending Club APR covers our break-even APR (25% of the 2015 book) changes realised risk-adjusted return (RAROC) from -12.9% (approve everything Lending Club approved) to **-6.0%**, an improvement of +6.9 pp (+53% relative to the size of the base figure).

75% of loans are priced below our break-even APR (mean gap +163 bp).

| Grade | Loans | LC APR | Break-even APR | Gap (bp) | Underpriced | Expected RAROC |
|---|---|---|---|---|---|---|
| A | 70,118 | 6.90% | 10.40% | +350 | 100% | -14.7% |
| B | 91,725 | 10.02% | 12.30% | +228 | 88% | -3.2% |
| C | 77,423 | 13.24% | 14.11% | +86 | 64% | 6.6% |
| D | 32,711 | 16.64% | 15.71% | -93 | 34% | 17.5% |
| E | 9,443 | 19.11% | 16.82% | -229 | 19% | 24.6% |
| F | 1,361 | 23.54% | 18.71% | -483 | 7% | 39.6% |
| G | 245 | 26.87% | 19.88% | -698 | 4% | 49.6% |

| Policy | Loans | Realised profit | Realised RAROC | Default rate |
|---|---|---|---|---|
| Approve all (LC) | 283,026 | -79,468,820 | -12.9% | 14.9% |
| APR >= break-even (ours) | 70,313 | -8,249,394 | -6.0% | 18.9% |
| PD <= 22.1% (profit-max cutoff) | 224,898 | -38,253,815 | -7.9% | 11.6% |

![apr](figures/pricing_apr_by_grade.png)
![frontier](figures/pricing_frontier.png)
