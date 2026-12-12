# PROGRESS

Data pending: the Lending Club file is still downloading. Before each data-dependent task, check
`data/raw/**/accepted_2007_to_2018*.csv*`. Until it exists, code is built and tested on a synthetic
dataset (`CREDIT_RISK_SYNTHETIC=1`, written under `synthetic/`); web data files carry `"_mock": true`.

Pre-flight: Node v26, Python 3.11.18 (.venv), libomp installed, remote `origin` set, remote was empty.

## Phases
- [ ] Phase 0 — Environment & scaffold (data check pending)
- [ ] Phase 1 — Ingest
- [ ] Phase 2 — Cleaning, target, sample, splits
- [ ] Phase 3 — EDA
- [ ] Phase 4 — Feature engineering
- [ ] Phase 5 — PD models
- [ ] Phase 6 — LGD
- [ ] Phase 7 — EAD & Expected Loss
- [ ] Phase 8 — Pricing, RAROC, approval policy
- [ ] Phase 9 — Survival / lifetime PD
- [ ] Phase 10 — Basel capital
- [ ] Phase 11 — IFRS 9 ECL
- [ ] Phase 12 — Stress test & Monte Carlo
- [ ] Phase 13 — Validation report
- [ ] Phase 14 — Web export
- [ ] Phase 15 — Frontend
- [ ] Phase 16 — Final run, README

## Known issues
(none yet)

## Push status
(none yet)
