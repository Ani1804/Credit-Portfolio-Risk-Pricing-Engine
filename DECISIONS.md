# DECISIONS

| Date | Decision | Reason | Alternatives |
|---|---|---|---|
| 2026-12-12 | Python 3.11 venv at `.venv` via `/opt/homebrew/bin/python3.11` | Matches spec; conda was active in the shell | system python 3.14 (wheel risk) |
| 2026-12-12 | `kaggle` left out of requirements.txt | Data is supplied manually by the user; no download wanted | pin kaggle anyway |
| 2026-12-12 | Local-only tooling files (`CLAUDE.md`, `PLAN.md`, `.claude/`, `.agents/`, `skills-lock.json`, kit zip) are gitignored | The repo must carry no tool attribution; these files name the tooling | commit them |
| 2026-12-12 | Synthetic mode (`CREDIT_RISK_SYNTHETIC=1`) writes everything under `synthetic/` | Lets the full pipeline and web app be built and tested before real data arrives | hand-written mock JSON |
| 2026-12-12 | Web data produced from the synthetic run carries `"_mock": true` and the UI shows a banner; a check fails the final run if any survive | Prevents synthetic numbers shipping as real | none |
| 2026-12-12 | Push to origin main after each commit, as required by the updated git rules | User instruction | push per phase |
| 2026-12-12 | int_rate stored as a decimal fraction, revol_util/bc_util/dti as percent points | Matches LC conventions where natural | all fractions |
| 2026-12-12 | Open book = Current, In Grace, Late (16-30), Late (31-120), Default; Default loans also stay in the PD sample if 36m and issued <= 2015 | IFRS 9 needs Stage 3, PD needs resolved outcomes | exclude Default from open book |
| 2026-12-12 | Added config keys: data.snapshot_date, data.max_missing_frac, el.ead_basis, survival.train_rows, finance.reference_rate, finance.placeholder_capital_ratio, montecarlo.loan_sample, synthetic overrides | Spec says all tunables live in config | hard-code |
| 2026-12-12 | EL uses EAD = scheduled balance at the mean observed default month of the loan's grade (`el.ead_basis: default_timing`) instead of the 12-month average balance | On the 2015 test set the 12m basis put predicted EL 28.7% above realised loss (fails the +/-25% check); default-timing basis is -12%. Observed EAD at default equals the scheduled balance at the default month (ratio 1.00). 12m EAD is still used for Stage 1 IFRS 9 and capital | keep 12m and loosen the check (rejected) |
| 2026-12-12 | LGD downstream uses the grade-average benchmark whenever the two-stage model has the higher test MAE | Plan allows using whichever is better; decided by `lgd_metrics.json` | always use model |
| 2026-12-12 | Pricing economics are per year of life: interest = APR x average scheduled balance, funding+opex on the same balance, EL / years, capital = Basel K x 12m EAD, hurdle charged on capital | Matches the break-even definition in the plan with a hand-checkable identity (tested) | flat rates on original principal |
| 2026-12-12 | "Our policy" = approve a loan only if its Lending Club APR covers our break-even APR; PD-sorted frontier cutoff maximises expected annual profit (before the capital charge) | EVA is negative for most loans under the 12% hurdle so an EVA-maximising PD cutoff degenerates to 10% approval; realised outcomes can only be used honestly for selection (no counterfactual prices) | re-price and simulate borrower response |
| 2026-12-12 | Headline uplift = (ours - LC) / abs(LC) realised RAROC, reported next to the pp change | Both realised RAROCs are negative on the 2015 vintage under the configured 4.5% funding and 2% opex | ratio of two negative numbers |
| 2026-12-12 | Basel K uses the 12-month PD = lifetime calibrated PD x Cox share of default by month 12, and 12m EAD | The IRB formula needs a one-year PD; the classifier PD is a 36-month probability | use lifetime PD (overstates capital) |
| 2026-12-12 | Cox model gives timing only; loan-level cumulative PD is anchored to the calibrated lifetime PD | The classifier PD includes the competing risk of prepayment; the Cox cause-specific curve does not | use Cox curve directly (overstates PD) |
