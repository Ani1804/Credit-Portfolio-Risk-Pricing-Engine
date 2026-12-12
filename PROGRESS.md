# PROGRESS

Data: real file at `data/raw/accepted_2007_to_2018q4.csv/accepted_2007_to_2018Q4.csv` (arrived 2026-12-12).
The synthetic dataset (`CREDIT_RISK_SYNTHETIC=1`, under `synthetic/`) is still used for fast tests.

Pre-flight: Node v26, Python 3.11.18 (.venv), libomp installed, remote `origin` set, remote was empty.

## Phases
- [x] Phase 0 — Environment & scaffold (raw file located; FRED macro downloaded)
- [x] Phase 1 — Ingest: 2,260,668 rows, 2007-06..2018-12, peak RSS 2.3 GB, macro 2006-01..2018-12 (real FRED)
- [x] Phase 2 — Cleaning (dev_mode 15%): train 26,314 / valid 24,386 / test 42,454 rows; default rate 12.8% / 13.5% / 14.8%
- [x] Phase 3 — EDA: 10 figures, 8 numeric findings (vintage default vs unemployment corr -0.77: expect satellite-sign fallback in Phase 12)
- [x] Phase 4 — Features: 41 features, 19 with IV >= 0.02 (fico_mid IV 0.149); WoE binner + tests
- [x] Phase 5 — PD (dev sample): scorecard test AUC 0.663, LightGBM test AUC 0.673, calibrated mean-PD gap -1.1pp; final full-data rerun pending
- [x] Phase 6 — LGD (dev sample): mean LGD 0.891; model MAE 0.0835 vs grade benchmark 0.0819 (not better on 3.4k defaults; recheck on full data, downstream uses the better one)
- [x] Phase 7 — EAD & EL (dev sample): predicted EL 36.1M vs realised 41.0M (-12.0%); default-timing EAD basis chosen (12m basis was +28.7%)
- [x] Phase 8 — Pricing (dev sample): break-even policy lifts realised RAROC -13.2% to -10.2% (+3.0pp, +22% rel.); 71% loans under break-even; all realised RAROC negative under 4.5% funding + 2% opex on 2015 vintage
- [x] Phase 9 — Survival (dev sample): Cox test C-index 0.660; m36 gap vs KM within 3pp for A-C, 4-9pp for D-F (2015 vintage deterioration; recheck on full data)
- [x] Phase 10 — Capital (dev sample): K = 9.61% of EAD, RWA 547M on 2015 test book; PD=0.02,LGD=0.9 -> K 0.0928
- [x] Phase 11 — IFRS 9 (dev sample, scaled): coverage S1 2.34% < S2 5.29% < S3 88.7%; total ECL 235M on 9.5B; 0 SICR-only loans (origination-only PD)
- [x] Phase 12 — Stress (dev sample): satellite b=0.097 (CI 0.094-0.100); EL rate 6.7% -> 8.4% -> 10.6% (baseline/adverse/severe); MC mean within 0.2% of EL, 99.9% VaR 59.5M
- [x] Phase 13 — Validation report generated from metrics JSON (HL p<0.001 on dev sample; PSI all stable)
- [x] Phase 14 — Web export (dev-sample data flagged _dev_sample): 14 files, 3.9 MB; trimmed trees reproduce reference scores < 1e-6
- [ ] Phase 15 — Frontend
- [ ] Phase 16 — Final run, README

## Known issues
(none yet)

## Push status
(none yet)
