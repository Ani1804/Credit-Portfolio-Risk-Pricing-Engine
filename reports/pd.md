# PD models

Out-of-time split: train 2007-2013, validation 2014, test 2015. Metrics below come from the dev_mode sample.

## Discrimination and calibration

| Model | Split | AUC | Gini | KS | Brier | Mean PD | Observed |
|---|---|---|---|---|---|---|---|
| WoE scorecard (calibrated) | train | 0.673 | 0.346 | 0.256 | 0.1072 | 12.83% | 12.82% |
| WoE scorecard (calibrated) | valid | 0.652 | 0.303 | 0.221 | 0.1124 | 13.45% | 13.45% |
| WoE scorecard (calibrated) | test | 0.663 | 0.326 | 0.234 | 0.1211 | 13.18% | 14.78% |
| LightGBM (monotone) (calibrated) | train | 0.768 | 0.536 | 0.397 | 0.1005 | 13.15% | 12.82% |
| LightGBM (monotone) (calibrated) | valid | 0.668 | 0.336 | 0.243 | 0.1115 | 13.45% | 13.45% |
| LightGBM (monotone) (calibrated) | test | 0.673 | 0.347 | 0.251 | 0.1202 | 13.65% | 14.78% |

Calibration method chosen: scorecard = platt, LightGBM = platt (5-fold out-of-fold validation Brier). Test mean-PD gap: scorecard -1.60pp, LightGBM -1.13pp.

Optuna: 40 trials, best validation AUC 0.6679; final model has 229 trees.

Monotone constraints applied: annual_inc (-), dti (+), delinq_2yrs (+), inq_last_6mths (+), pub_rec (+), revol_util (+), mort_acc (-), acc_open_past_24mths (+), bc_util (+), percent_bc_gt_75 (+), credit_history_months (-), fico_mid (-), log_annual_inc (-), loan_to_income (+).

## Figures

![reliability gbm](figures/pd_reliability_gbm.png)
![reliability scorecard](figures/pd_reliability_scorecard.png)
![shap beeswarm](figures/shap_beeswarm.png)
![shap importance](figures/shap_importance.png)
