# Expected loss

EL = PD x LGD x EAD, with PD the calibrated lifetime (36-month) default probability and EAD per `el.ead_basis = default_timing`.

Test portfolio: exposure 541,271,300, predicted EL 36,106,617 (6.67%), realised loss 41,030,292 (7.58%); predicted is -12.0% vs realised.

Alternative EAD basis (12m): EL rate 9.75%.
Observed EAD at default is 1.00x the scheduled balance at the default month (median).

| Grade | Loans | EL rate | Realised rate | Mean PD | Mean LGD |
|---|---|---|---|---|---|
| A | 10,469 | 3.53% | 2.33% | 7.72% | 91.0% |
| B | 13,769 | 5.71% | 5.84% | 12.33% | 89.8% |
| C | 11,750 | 8.59% | 10.11% | 16.47% | 89.3% |
| D | 4,861 | 10.69% | 15.25% | 19.95% | 89.6% |
| E | 1,370 | 13.26% | 21.70% | 23.41% | 88.2% |
| F | 200 | 15.29% | 26.21% | 26.26% | 87.1% |
| G | 35 | 14.82% | 18.48% | 26.07% | 87.4% |

![el](figures/el_vs_realised_by_grade.png)
