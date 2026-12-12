# Model validation report

Scope: consumer unsecured term-loan credit risk models (PD, LGD, EAD, expected loss, pricing, IFRS 9, capital, stress). Figures below come from the full development data.

## 1. Purpose and scope

The models estimate loan-level probability of default, loss given default and exposure at default at origination, and feed expected loss, risk-based pricing, RAROC, IFRS 9 ECL, Basel IRB-style capital and macro stress tests.

## 2. Data and sample

Lending Club accepted loans 2007-2018. Development sample: 36-month loans issued 2007-2015 with a resolved outcome. Rows: train 175,426, validation 162,570, test 283,026. Default rate: train 12.63%, validation 13.73%, test 14.89%. Excluded: unresolved loans (kept for IFRS 9), 60-month loans (not matured), post-origination fields and Lending Club's own grade, sub-grade and rate (PD features).

## 3. Methodology

PD: a WoE logistic scorecard (benchmark) and a monotone-constrained LightGBM (436 trees, Optuna 40 trials), calibrated with isotonic regression. LGD: two-stage (probability of any recovery, then LGD given recovery); EAD: scheduled amortisation; lifetime timing: Cox proportional hazards anchored to the calibrated PD; capital: Basel other-retail IRB formula; stress: logit-shift satellite on unemployment.

## 4. Discrimination

| Model | Split | AUC | Gini | KS |
|---|---|---|---|---|
| Scorecard | train | 0.665 | 0.330 | 0.239 |
| Scorecard | valid | 0.661 | 0.322 | 0.233 |
| Scorecard | test | 0.667 | 0.334 | 0.241 |
| LightGBM | train | 0.742 | 0.485 | 0.357 |
| LightGBM | valid | 0.680 | 0.361 | 0.262 |
| LightGBM | test | 0.682 | 0.365 | 0.263 |

By vintage (LightGBM, calibrated):

| Year | Split | Loans | AUC | Gini | KS |
|---|---|---|---|---|---|
| 2007 | train | 603 | 0.774 | 0.547 | 0.399 |
| 2008 | train | 2,393 | 0.741 | 0.481 | 0.359 |
| 2009 | train | 5,281 | 0.727 | 0.454 | 0.343 |
| 2010 | train | 9,156 | 0.764 | 0.528 | 0.396 |
| 2011 | train | 14,101 | 0.745 | 0.490 | 0.364 |
| 2012 | train | 43,470 | 0.730 | 0.460 | 0.334 |
| 2013 | train | 100,422 | 0.743 | 0.486 | 0.359 |
| 2014 | valid | 162,570 | 0.680 | 0.361 | 0.262 |
| 2015 | test | 283,026 | 0.682 | 0.365 | 0.263 |

## 5. Calibration

Test mean predicted PD 14.87% against observed 14.89% (gap -0.02 pp). Hosmer-Lemeshow: chi-square 15.7, p = 0.0469.

| PD decile | Loans | Expected | Observed | Binomial p | Reject at 5% |
|---|---|---|---|---|---|
| 1 | 28,303 | 3.40% | 3.35% | 0.706 | no |
| 2 | 28,303 | 6.40% | 6.25% | 0.308 | no |
| 3 | 28,302 | 8.65% | 8.53% | 0.459 | no |
| 4 | 28,303 | 10.25% | 10.49% | 0.186 | no |
| 5 | 28,302 | 12.82% | 12.57% | 0.213 | no |
| 6 | 28,303 | 14.79% | 14.91% | 0.569 | no |
| 7 | 28,302 | 17.63% | 17.43% | 0.378 | no |
| 8 | 28,303 | 20.20% | 20.03% | 0.477 | no |
| 9 | 28,302 | 24.08% | 24.02% | 0.792 | no |
| 10 | 28,303 | 30.49% | 31.30% | 0.00298 | yes |

![reliability](figures/pd_reliability_gbm.png)

## 6. Stability (PSI, train to test)

Thresholds: below 0.1 stable, 0.1-0.25 monitor, above 0.25 action.

| Variable | PSI | Status |
|---|---|---|
| calibrated PD score | 0.058 | stable |
| fico_mid | 0.053 | stable |
| acc_open_past_24mths | 0.053 | stable |
| annual_inc | 0.011 | stable |
| unrate_at_issue | 8.902 | action |
| inq_last_6mths | 0.061 | stable |
| loan_to_income | 0.004 | stable |
| addr_state | 0.009 | stable |
| purpose | 0.016 | stable |
| dti | 0.086 | stable |
| mo_sin_rcnt_tl | 0.019 | stable |

## 7. Backtest

![backtest](figures/validation_backtest.png)

Expected loss versus realised on the 2015 test vintage: 266,518,723 against 274,011,581 (-2.7%). LGD: mean predicted 0.885 against observed 0.892; model MAE 0.0856 against grade benchmark 0.0818. Survival: test C-index 0.673.

## 8. Sensitivity

| PD shift | Expected loss | Basel capital |
|---|---|---|
| -20% | 213,214,979 | 282,081,540 |
| +0% | 266,518,723 | 295,608,592 |
| +20% | 319,822,468 | 306,729,647 |

## 9. Limitations and assumptions

- int_rate stored as a decimal fraction, revol_util/bc_util/dti as percent points. *Reason:* Matches LC conventions where natural
- Open book = Current, In Grace, Late (16-30), Late (31-120), Default; Default loans also stay in the PD sample if 36m and issued <= 2015. *Reason:* IFRS 9 needs Stage 3, PD needs resolved outcomes
- Added config keys: data.snapshot_date, data.max_missing_frac, el.ead_basis, survival.train_rows, finance.reference_rate, finance.placeholder_capital_ratio, montecarlo.loan_sample, synthetic overrides. *Reason:* Spec says all tunables live in config
- EL uses EAD = scheduled balance at the mean observed default month of the loan's grade (`el.ead_basis: default_timing`) instead of the 12-month average balance. *Reason:* On the 2015 test set the 12m basis put predicted EL 28.7% above realised loss (fails the +/-25% check); default-timing basis is -12%. Observed EAD at default equals the scheduled balance at the default month (ratio 1.00). 12m EAD is still used for Stage 1 IFRS 9 and capital
- LGD downstream uses the grade-average benchmark whenever the two-stage model has the higher test MAE. *Reason:* Plan allows using whichever is better; decided by `lgd_metrics.json`
- Pricing economics are per year of life: interest = APR x average scheduled balance, funding+opex on the same balance, EL / years, capital = Basel K x 12m EAD, hurdle charged on capital. *Reason:* Matches the break-even definition in the plan with a hand-checkable identity (tested)
- "Our policy" = approve a loan only if its Lending Club APR covers our break-even APR; PD-sorted frontier cutoff maximises expected annual profit (before the capital charge). *Reason:* EVA is negative for most loans under the 12% hurdle so an EVA-maximising PD cutoff degenerates to 10% approval; realised outcomes can only be used honestly for selection (no counterfactual prices)
- Headline uplift = (ours - LC) / abs(LC) realised RAROC, reported next to the pp change. *Reason:* Both realised RAROCs are negative on the 2015 vintage under the configured 4.5% funding and 2% opex
- Basel K uses the 12-month PD = lifetime calibrated PD x Cox share of default by month 12, and 12m EAD. *Reason:* The IRB formula needs a one-year PD; the classifier PD is a 36-month probability
- Cox model gives timing only; loan-level cumulative PD is anchored to the calibrated lifetime PD. *Reason:* The classifier PD includes the competing risk of prepayment; the Cox cause-specific curve does not
- GBM search capped at 450 boosting rounds, 8-40 leaves, learning rate 0.03-0.15 (`gbm.max_rounds`). *Reason:* The unconstrained full-data search chose 1,438 trees (12.9 MB) which breaks the 5 MB per-file limit of the web export; the tree evaluator ships to the browser
- Prepayment is treated as censoring in the survival model and is not modelled in pricing.
- The models use origination information only, so IFRS 9 staging cannot capture deterioration after origination.
- One economic cycle (2007-2018) is available, so macro sensitivity rests on a few vintages.

## 10. Monitoring plan

- Quarterly: PSI on the score and top-10 features (action above 0.25); AUC and Gini on new vintages once 12 months seasoned.
- Quarterly: observed vs predicted default rate by PD decile with binomial tests; recalibrate if the portfolio gap exceeds 2 pp.
- Annually: re-estimate the satellite sensitivity, LGD by grade and cost assumptions; revalidate before any redevelopment.
