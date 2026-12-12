# LGD model

Defaulted loans: {'train': 3373, 'valid': 3281, 'test': 6276}. Mean observed LGD 89.1%; 78.7% of defaults had any recovery.

| | MAE | RMSE |
|---|---|---|
| Two-stage model | 0.0835 | 0.1273 |
| Grade-average benchmark | 0.0819 | 0.1277 |

Test mean predicted LGD 0.890 vs observed 0.892. The two-stage model does NOT beat the grade benchmark on MAE; the better of the two is used downstream.

![dist](figures/lgd_distribution.png)
![calib](figures/lgd_calibration.png)
