# PD models

Out-of-time split: train 2007-2013, validation 2014, test 2015. Full data.

## Discrimination and calibration

| Model | Split | AUC | Gini | KS | Brier | Mean PD | Observed |
|---|---|---|---|---|---|---|---|
| WoE scorecard (calibrated) | train | 0.665 | 0.330 | 0.239 | 0.1061 | 13.16% | 12.63% |
| WoE scorecard (calibrated) | valid | 0.661 | 0.322 | 0.233 | 0.1138 | 13.73% | 13.73% |
| WoE scorecard (calibrated) | test | 0.667 | 0.334 | 0.241 | 0.1214 | 13.30% | 14.89% |
| LightGBM (monotone) (calibrated) | train | 0.742 | 0.485 | 0.357 | 0.1009 | 13.00% | 12.63% |
| LightGBM (monotone) (calibrated) | valid | 0.680 | 0.361 | 0.262 | 0.1126 | 13.73% | 13.73% |
| LightGBM (monotone) (calibrated) | test | 0.682 | 0.365 | 0.263 | 0.1199 | 14.87% | 14.89% |

Calibration method chosen: scorecard = platt, LightGBM = isotonic (5-fold out-of-fold validation Brier). Test mean-PD gap: scorecard -1.59pp, LightGBM -0.02pp.

Optuna: 40 trials, best validation AUC 0.6797; final model has 436 trees.

Monotone constraints applied: annual_inc (-), dti (+), delinq_2yrs (+), inq_last_6mths (+), pub_rec (+), revol_util (+), mort_acc (-), acc_open_past_24mths (+), bc_util (+), percent_bc_gt_75 (+), credit_history_months (-), fico_mid (-), log_annual_inc (-), loan_to_income (+).

## Figures

![reliability gbm](figures/pd_reliability_gbm.png)
![reliability scorecard](figures/pd_reliability_scorecard.png)
![shap beeswarm](figures/shap_beeswarm.png)
![shap importance](figures/shap_importance.png)
