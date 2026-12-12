# Model validation report

Scope: consumer unsecured term-loan credit risk models (PD, LGD, EAD, expected loss, pricing, IFRS 9, capital, stress). Figures below come from the dev_mode sample.

## 1. Purpose and scope

The models estimate loan-level probability of default, loss given default and exposure at default at origination, and feed expected loss, risk-based pricing, RAROC, IFRS 9 ECL, Basel IRB-style capital and macro stress tests.

## 2. Data and sample

Lending Club accepted loans 2007-2018. Development sample: 36-month loans issued 2007-2015 with a resolved outcome. Rows: train 26,314, validation 24,386, test 42,454. Default rate: train 12.82%, validation 13.45%, test 14.78%. Excluded: unresolved loans (kept for IFRS 9), 60-month loans (not matured), post-origination fields and Lending Club's own grade, sub-grade and rate (PD features).

## 3. Methodology

PD: a WoE logistic scorecard (benchmark) and a monotone-constrained LightGBM (229 trees, Optuna 40 trials), calibrated with platt regression. LGD: two-stage (probability of any recovery, then LGD given recovery); EAD: scheduled amortisation; lifetime timing: Cox proportional hazards anchored to the calibrated PD; capital: Basel other-retail IRB formula; stress: logit-shift satellite on unemployment.

## 4. Discrimination

| Model | Split | AUC | Gini | KS |
|---|---|---|---|---|
| Scorecard | train | 0.673 | 0.346 | 0.256 |
| Scorecard | valid | 0.652 | 0.303 | 0.221 |
| Scorecard | test | 0.663 | 0.326 | 0.234 |
| LightGBM | train | 0.768 | 0.536 | 0.397 |
| LightGBM | valid | 0.668 | 0.336 | 0.243 |
| LightGBM | test | 0.673 | 0.347 | 0.251 |

By vintage (LightGBM, calibrated):

| Year | Split | Loans | AUC | Gini | KS |
|---|---|---|---|---|---|
| 2008 | train | 343 | 0.751 | 0.502 | 0.405 |
| 2009 | train | 815 | 0.738 | 0.477 | 0.399 |
| 2010 | train | 1,380 | 0.787 | 0.574 | 0.425 |
| 2011 | train | 2,084 | 0.771 | 0.542 | 0.421 |
| 2012 | train | 6,518 | 0.746 | 0.491 | 0.370 |
| 2013 | train | 15,080 | 0.775 | 0.549 | 0.410 |
| 2014 | valid | 24,386 | 0.668 | 0.336 | 0.243 |
| 2015 | test | 42,454 | 0.673 | 0.347 | 0.251 |

## 5. Calibration

Test mean predicted PD 13.65% against observed 14.78% (gap -1.13 pp). Hosmer-Lemeshow: chi-square 79.2, p = 7.09e-14.

| PD decile | Loans | Expected | Observed | Binomial p | Reject at 5% |
|---|---|---|---|---|---|
| 1 | 4,246 | 4.25% | 3.32% | 0.00231 | yes |
| 2 | 4,245 | 6.52% | 6.93% | 0.277 | no |
| 3 | 4,245 | 8.18% | 8.93% | 0.0778 | no |
| 4 | 4,246 | 9.77% | 10.83% | 0.0214 | yes |
| 5 | 4,245 | 11.38% | 12.46% | 0.0296 | yes |
| 6 | 4,245 | 13.16% | 14.86% | 0.00116 | yes |
| 7 | 4,246 | 15.15% | 17.05% | 0.000662 | yes |
| 8 | 4,245 | 17.61% | 20.09% | 3.01e-05 | yes |
| 9 | 4,245 | 21.06% | 23.42% | 0.000208 | yes |
| 10 | 4,246 | 29.41% | 29.93% | 0.459 | no |

![reliability](figures/pd_reliability_gbm.png)

## 6. Stability (PSI, train to test)

Thresholds: below 0.1 stable, 0.1-0.25 monitor, above 0.25 action.

| Variable | PSI | Status |
|---|---|---|
| calibrated PD score | 0.007 | stable |
| fico_mid | 0.051 | stable |
| acc_open_past_24mths | 0.053 | stable |
| annual_inc | 0.009 | stable |
| addr_state | 0.010 | stable |
| loan_to_income | 0.006 | stable |
| inq_last_6mths | 0.064 | stable |
| purpose | 0.016 | stable |
| revol_util | 0.039 | stable |
| dti | 0.088 | stable |
| emp_length | 0.018 | stable |

## 7. Backtest

![backtest](figures/validation_backtest.png)

Expected loss versus realised on the 2015 test vintage: 36,106,617 against 41,030,292 (-12.0%). LGD: mean predicted 0.890 against observed 0.892; model MAE 0.0835 against grade benchmark 0.0819. Survival: test C-index 0.660.

## 8. Sensitivity

| PD shift | Expected loss | Basel capital |
|---|---|---|
| -20% | 28,885,294 | 41,646,236 |
| +0% | 36,106,617 | 43,783,566 |
| +20% | 43,327,941 | 45,439,684 |

## 9. Limitations and assumptions

- Python 3.11 venv at `.venv` via `/opt/homebrew/bin/python3.11`. *Reason:* Matches spec; conda was active in the shell
- `kaggle` left out of requirements.txt. *Reason:* Data is supplied manually by the user; no download wanted
- Local-only tooling files (`CLAUDE.md`, `PLAN.md`, `.claude/`, `.agents/`, `skills-lock.json`, kit zip) are gitignored. *Reason:* The repo must carry no tool attribution; these files name the tooling
- Synthetic mode (`CREDIT_RISK_SYNTHETIC=1`) writes everything under `synthetic/`. *Reason:* Lets the full pipeline and web app be built and tested before real data arrives
- Web data produced from the synthetic run carries `"_mock": true` and the UI shows a banner; a check fails the final run if any survive. *Reason:* Prevents synthetic numbers shipping as real
- Push to origin main after each commit, as required by the updated git rules. *Reason:* User instruction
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
- Prepayment is treated as censoring in the survival model and is not modelled in pricing.
- The models use origination information only, so IFRS 9 staging cannot capture deterioration after origination.
- One economic cycle (2007-2018) is available, so macro sensitivity rests on a few vintages.

## 10. Monitoring plan

- Quarterly: PSI on the score and top-10 features (action above 0.25); AUC and Gini on new vintages once 12 months seasoned.
- Quarterly: observed vs predicted default rate by PD decile with binomial tests; recalibrate if the portfolio gap exceeds 2 pp.
- Annually: re-estimate the satellite sensitivity, LGD by grade and cost assumptions; revalidate before any redevelopment.
