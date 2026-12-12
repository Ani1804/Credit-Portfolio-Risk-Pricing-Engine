# PROGRESS

STATUS: COMPLETE. Final run on full data (dev_mode: false), 2026-12-12.

Data: `data/raw/accepted_2007_to_2018q4.csv/accepted_2007_to_2018Q4.csv` (2,260,668 loans). Python 3.11 venv, Node 26.

## Phases
- [x] Phase 0: scaffold, config, Makefile, tests layout
- [x] Phase 1: ingest, 2,260,668 rows in under 3 GB peak memory, real FRED macro series
- [x] Phase 2: sample and splits, train 175,426 / valid 162,570 / test 283,026 loans; default rate 12.6% / 13.7% / 14.9%
- [x] Phase 3: EDA, 10 figures with numeric findings
- [x] Phase 4: 41 features, WoE binner, leakage and split tests
- [x] Phase 5: PD, LightGBM test AUC 0.683 vs scorecard 0.667; calibrated (isotonic) mean PD within 0.02 pp of observed
- [x] Phase 6: LGD, mean LGD 89.2%; two-stage MAE 0.0856 vs grade average 0.0818 (grade average used)
- [x] Phase 7: EL $266.5M vs realised $274.0M (-2.7%); default-timing EAD basis
- [x] Phase 8: pricing, 75% of loans below break-even; realised RAROC -12.9% to -6.0% with break-even approval
- [x] Phase 9: survival, Cox test C-index 0.673
- [x] Phase 10: Basel capital with unit tests
- [x] Phase 11: IFRS 9, ECL $278.1M on $9.54B, coverage rises across stages
- [x] Phase 12: stress and Monte Carlo, loss rate 7.4% to 8.2% (baseline to severe), 99.9% VaR $407.3M, MC mean within 0.3% of analytic EL
- [x] Phase 13: validation report generated from metrics
- [x] Phase 14: web export, 14 files, largest 2.4 MB
- [x] Phase 15: Next.js app, 9 pages, parity tests (1,000 loans), 14 browser tests, design review in `web/DESIGN_REVIEW.md`
- [x] Phase 16: README, resume bullets, full-data run

## Known issues
- Survival: Cox timing under-predicts month-36 default for grades D to G (-4.6 to -13 pp) because the proportional-hazards test flags the PD covariate and 2015 was a worse vintage; levels are anchored to the calibrated PD, so EL and ECL are unaffected. Fallback (discrete-time hazard) not built.
- LGD: the two-stage model does not beat the grade average on test MAE; the average is used downstream.
- Stress: the fitted unemployment sensitivity is small on the full data (0.023), so the severe scenario raises losses modestly.
- Realised RAROC is negative for the whole 2015 book under the configured 4.5% funding and 2% operating cost; the policy result is an improvement, not a profit.

## Push status
All commits pushed to origin main. GitHub Pages deploys from the workflow; Vercel config in web/vercel.json.
