# LGD model

Defaulted loans: {'train': 22157, 'valid': 22315, 'test': 42132}. Mean observed LGD 89.2%; 78.7% of defaults had any recovery.

| | MAE | RMSE |
|---|---|---|
| Two-stage model | 0.0856 | 0.1279 |
| Grade-average benchmark | 0.0818 | 0.1281 |

Test mean predicted LGD 0.885 vs observed 0.892. The two-stage model does NOT beat the grade benchmark on MAE; the better of the two is used downstream.

![dist](figures/lgd_distribution.png)
![calib](figures/lgd_calibration.png)
