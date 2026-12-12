# Expected loss

EL = PD x LGD x EAD, with PD the calibrated lifetime (36-month) default probability and EAD per `el.ead_basis = default_timing`.

Test portfolio: exposure 3,624,300,800, predicted EL 266,518,723 (7.35%), realised loss 274,011,581 (7.56%); predicted is -2.7% vs realised.

Alternative EAD basis (12m): EL rate 10.93%.
Observed EAD at default is 1.00x the scheduled balance at the default month (median).

| Grade | Loans | EL rate | Realised rate | Mean PD | Mean LGD |
|---|---|---|---|---|---|
| A | 70,118 | 3.72% | 2.35% | 7.97% | 90.7% |
| B | 91,725 | 6.43% | 5.66% | 13.53% | 89.9% |
| C | 77,423 | 9.35% | 10.26% | 18.24% | 89.4% |
| D | 32,711 | 12.11% | 15.28% | 21.85% | 89.3% |
| E | 9,443 | 14.15% | 20.13% | 24.99% | 88.7% |
| F | 1,361 | 17.56% | 27.77% | 28.04% | 88.0% |
| G | 245 | 19.57% | 33.48% | 30.76% | 90.8% |

![el](figures/el_vs_realised_by_grade.png)
