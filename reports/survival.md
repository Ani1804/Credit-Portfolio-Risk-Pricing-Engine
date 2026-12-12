# Lifetime PD (survival)

Cox PH on 26,314 training loans; duration = months from issue to last payment (+1); prepayment is treated as censoring (limitation: this gives a cause-specific hazard). Loan-level cumulative PD is anchored to the calibrated lifetime PD and uses the Cox curve for timing only.

Test concordance index: **0.660**. Proportional-hazards violations (p<0.01): none.

| Grade | Loans | KM cum. default m36 | Cox predicted m36 | Diff (pp) |
|---|---|---|---|---|
| A | 10,469 | 7.6% | 8.5% | +0.9 |
| B | 13,769 | 17.0% | 15.5% | -1.5 |
| C | 11,750 | 26.6% | 23.3% | -3.3 |
| D | 4,861 | 34.7% | 30.3% | -4.4 |
| E | 1,370 | 46.4% | 37.7% | -8.8 |
| F | 200 | 51.2% | 44.3% | -6.9 |
| G | 35 | 45.3% | 44.3% | -1.0 |

![km](figures/survival_km_vs_cox.png)
