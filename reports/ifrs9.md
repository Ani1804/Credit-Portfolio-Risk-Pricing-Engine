# IFRS 9 expected credit loss

Open book at 2018-12-01: 136,891 loans scored (dev sample, results scaled x6.7); exposure 9,529,635,010, ECL 234,827,148 (2.46%).

Staging: Stage 1 current; Stage 2 in grace / 16-30 / 31-120 days late (30 dpd backstop) or remaining-life PD above 3x origination PD (0 loans by SICR alone, because origination-only PD cannot deteriorate); Stage 3 Default status.

| Stage | Loans | Exposure | ECL | Coverage |
|---|---|---|---|---|
| 1 | 131,717 | 9,146,329,318 | 214,228,257 | 2.34% |
| 2 | 5,170 | 382,940,650 | 20,275,281 | 5.29% |
| 3 | 4 | 365,041 | 323,610 | 88.65% |

Coverage rises from Stage 1 to Stage 2 to Stage 3.

![cov](figures/ifrs9_coverage.png)
