# Stress testing and credit VaR

Satellite model: logit-link sensitivity b = 0.097 per percentage point of unemployment (satellite; 95% CI 0.094 to 0.100, 29 vintage quarters).

| Scenario | Shock (pp) | EL rate | Capital | RAROC |
|---|---|---|---|---|
| baseline | +0 | 6.67% | 43,783,566 | 3.3% |
| adverse | +3 | 8.44% | 46,309,155 | -3.8% |
| severe | +6 | 10.56% | 48,826,284 | -11.4% |

Monte Carlo: 20,000 simulations on 42,454 loans.

| Scenario | Mean loss | Analytic EL | 99% VaR | 99.9% VaR | ES 99% | Basel capital |
|---|---|---|---|---|---|---|
| baseline | 13,444,263 | 13,469,238 | 40,309,501 | 59,487,020 | 48,337,294 | 43,783,566 |
| adverse | 17,714,532 | 17,744,804 | 50,535,229 | 72,249,129 | 59,736,651 | 46,309,155 |
| severe | 23,231,329 | 23,265,335 | 62,765,156 | 87,905,246 | 73,369,929 | 48,826,284 |

Checks: mean within 3% of analytic EL = True; VaR increases with confidence = True.

![mc](figures/mc_loss_distribution.png)
![stress](figures/stress_scenarios.png)
