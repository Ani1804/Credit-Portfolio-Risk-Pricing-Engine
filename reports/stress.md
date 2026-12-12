# Stress testing and credit VaR

Satellite model: logit-link sensitivity b = 0.023 per percentage point of unemployment (satellite; 95% CI 0.022 to 0.023, 34 vintage quarters).

| Scenario | Shock (pp) | EL rate | Capital | RAROC |
|---|---|---|---|---|
| baseline | +0 | 7.35% | 295,608,592 | 0.6% |
| adverse | +3 | 7.77% | 299,569,463 | -1.0% |
| severe | +6 | 8.20% | 303,543,400 | -2.7% |

Monte Carlo: 20,000 simulations on 50,000 loans (scaled x5.66 to the full test book).

| Scenario | Mean loss | Analytic EL | 99% VaR | 99.9% VaR | ES 99% | Basel capital |
|---|---|---|---|---|---|---|
| baseline | 102,451,663 | 102,154,837 | 285,700,468 | 407,335,300 | 336,068,948 | 295,207,651 |
| adverse | 109,266,514 | 108,962,842 | 300,674,938 | 425,629,749 | 353,283,770 | 299,160,594 |
| severe | 116,517,358 | 116,196,316 | 316,441,437 | 447,123,259 | 371,254,842 | 303,127,486 |

Checks: mean within 3% of analytic EL = True; VaR increases with confidence = True.

![mc](figures/mc_loss_distribution.png)
![stress](figures/stress_scenarios.png)
