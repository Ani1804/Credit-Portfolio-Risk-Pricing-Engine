# Lifetime PD (survival)

Cox PH on 175,426 training loans; duration = months from issue to last payment (+1); prepayment is treated as censoring (limitation: this gives a cause-specific hazard). Loan-level cumulative PD is anchored to the calibrated lifetime PD and uses the Cox curve for timing only.

Test concordance index: **0.673**. Proportional-hazards violations (p<0.01): ['logit_pd'].

| Grade | Loans | KM cum. default m36 | Cox predicted m36 | Diff (pp) |
|---|---|---|---|---|
| A | 70,118 | 7.8% | 10.3% | +2.5 |
| B | 91,725 | 17.0% | 18.3% | +1.3 |
| C | 77,423 | 27.2% | 25.9% | -1.3 |
| D | 32,711 | 35.9% | 32.0% | -3.9 |
| E | 9,443 | 43.6% | 37.4% | -6.2 |
| F | 1,361 | 55.4% | 42.7% | -12.7 |
| G | 245 | 57.8% | 47.3% | -10.5 |

![km](figures/survival_km_vs_cox.png)
