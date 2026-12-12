# Credit Portfolio Risk and Pricing Engine

I built an end-to-end consumer credit risk system on the public Lending Club loan book (2.26 million loans, 2007 to 2018). Loan-level models for probability of default, loss given default and exposure at default feed expected loss, risk-based pricing with RAROC, IFRS 9 provisions, Basel capital and macro stress tests. Everything is trained on origination data only and judged out of time: train on 2007 to 2013 vintages, tune on 2014, test on 2015. The web app runs the trained models in the browser.

**Live demo:** [ani1804.github.io/Credit-Portfolio-Risk-Pricing-Engine](https://ani1804.github.io/Credit-Portfolio-Risk-Pricing-Engine/) · **Source:** [Ani1804/Credit-Portfolio-Risk-Pricing-Engine](https://github.com/Ani1804/Credit-Portfolio-Risk-Pricing-Engine)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="web/public/diagrams/pipeline-dark.svg">
    <img alt="Pipeline from loans through PD, LGD and EAD to expected loss, pricing, IFRS 9, capital and stress" src="web/public/diagrams/pipeline-light.svg" width="100%">
  </picture>
</p>

<p align="center">
  <img alt="Overview page" src="docs/screenshots/overview.png" width="49%">
  <img alt="Loan pricer page" src="docs/screenshots/pricer.png" width="49%">
</p>

## Headline results

Out-of-time test on 283,026 loans issued in 2015, which the models never saw.

| Measure | Result |
|---|---|
| PD discrimination (LightGBM) | AUC 0.682, Gini 0.365, KS 0.263 (scorecard AUC 0.667) |
| PD calibration | mean predicted 14.87% vs observed 14.89% |
| LGD error (MAE) | 0.0856 two-stage vs 0.0818 grade average; mean LGD 89.2% |
| Expected vs realised loss | $266.5M predicted vs $274.0M realised (-2.7%) |
| Pricing policy | approving only loans whose Lending Club rate covers my break-even APR moves realised RAROC from -12.9% to -6.0% (+6.9 pp); 75% of loans are priced below break-even |
| Stressed loss rate | 7.4% baseline, 7.8% adverse (+3 pp unemployment), 8.2% severe (+6 pp) |
| 99.9% credit VaR (one year) | $407.3M baseline, $447.1M severe |
| IFRS 9 ECL on the open book | $278.1M on $9.54B exposure |
| Survival timing | Cox concordance 0.673 on the test vintage |

## What is in it

- **Data and leakage control.** DuckDB converts the 1.6 GB CSV to parquet without loading it into pandas. Only information known at origination can reach a PD feature; a test enforces the banned list. Lending Club's own grade and rate are kept out of the PD model so it is an independent view of risk.
- **PD.** A weight-of-evidence logistic scorecard as the benchmark, and a monotone-constrained LightGBM tuned with Optuna, calibrated by isotonic or Platt (chosen on out-of-fold Brier score). SHAP for global drivers; path-attribution reason codes per loan.
- **LGD, EAD, expected loss.** A two-stage recovery model against a grade-average benchmark; exposure from the amortisation schedule; EL = PD x LGD x EAD checked against realised 2015 losses.
- **Pricing.** Break-even APR per loan (Brent root finder) that covers expected loss, funding, operating cost and a 12% hurdle on Basel capital; RAROC; an approval frontier and a policy comparison on realised outcomes.
- **IFRS 9, capital, stress.** Staging and 12-month or lifetime ECL on the open book; Basel retail IRB capital; an unemployment satellite model for stress scenarios; a one-factor Vasicek Monte Carlo for credit VaR and expected shortfall.
- **Validation.** A model-risk style report generated from the metric files: discrimination by vintage, calibration tests, stability (PSI), backtest, sensitivity, limitations.
- **Web app.** A static Next.js site. The loan pricer evaluates the exported LightGBM trees in TypeScript, tested for parity against the Python reference on 1,000 loans.

```mermaid
flowchart LR
  A[Lending Club loans] --> B[Origination features]
  B --> C[PD]
  C --> D[LGD]
  D --> E[EAD]
  E --> F[Expected loss]
  F --> G[Pricing and RAROC]
  F --> H[IFRS 9 ECL]
  F --> I[Basel capital]
  F --> J[Stress and VaR]
  G & H & I & J --> K[Static web app]
```

## Figures

| | |
|---|---|
| ![Calibration](reports/figures/pd_reliability_gbm.png) | ![SHAP](reports/figures/shap_importance.png) |
| ![EL vs realised](reports/figures/el_vs_realised_by_grade.png) | ![Break-even APR](reports/figures/pricing_apr_by_grade.png) |
| ![Frontier](reports/figures/pricing_frontier.png) | ![Loss distribution](reports/figures/mc_loss_distribution.png) |

## Reproduce

```bash
# 1. Put the Lending Club accepted-loans CSV under data/raw/ (Kaggle: wordsforthewise/lending-club)
make setup && make all          # ingest to web export, then web lint, types, unit and browser tests
cd web && npm install && npm run dev
```

Python 3.11 and Node 20+ are needed; on macOS LightGBM also needs `brew install libomp`. All tunable numbers (rates, costs, split years, trial counts) are in `config.yaml`. The pipeline diagram is TikZ: `docs/diagrams/build.sh` rebuilds the SVGs (needs `tectonic` and `poppler`).

## Deploy

The site is a static export with no server; all numbers are precomputed JSON in `web/public/data`.

- **GitHub Pages (used for the live demo).** In the repo, open Settings, then Pages, and set the source to GitHub Actions. The workflow in `.github/workflows/pages.yml` builds `web/` and deploys it on every push to `main`.
- **Vercel (optional).** Choose Add New Project, import the repo, set the Root Directory to `web`, keep the Next.js preset and deploy.

## Repository layout

```
src/credit_risk/   pipeline modules (ingest, features, pd_*, lgd, ead, expected_loss, pricing, capital, ifrs9, stress, montecarlo, validation, export_web)
tests/             unit tests for every financial formula, leakage and split tests
reports/           figures, metrics JSON and the model validation report
web/               Next.js app, in-browser model engine (lib/model), end-to-end tests
docs/diagrams/     TikZ source for the pipeline diagram
config.yaml        every tunable number
```

## Limitations

- Models use origination data only, so IFRS 9 staging cannot see deterioration after origination, and Stage 2 comes from delinquency status.
- Prepayment is treated as censoring in the survival model and is not priced; 60-month loans reuse the 36-month models in the IFRS 9 view.
- One economic cycle (2007 to 2018) supports the stress sensitivity, and on the full data it is small (0.023 on the logit scale per point of unemployment), so the severe scenario raises losses only modestly.
- Survival timing under-predicts the riskiest grades (D to G) at month 36; the level is anchored to the calibrated PD, so loss figures are unaffected, but the monthly path for those grades is approximate.
- The two-stage LGD model does not beat the grade average on test MAE, so the grade average is used downstream.
- The policy comparison selects which loans to approve on realised outcomes; it does not re-price loans or model borrower response. Realised RAROC is negative for the whole 2015 book under the configured 4.5% funding and 2% operating cost, so the comparison is about improvement, not absolute profit.
- Predicted loss under-shoots the riskiest 2015 grades, a vintage-drift effect the validation report documents.

## With more time

- Add behavioural data for staging and a competing-risk prepayment model.
- Re-price with an elasticity model and simulate borrower response.
- Fit the stress model across more than one cycle and monitor drift quarterly.

Built by Anirudh Sriram.
