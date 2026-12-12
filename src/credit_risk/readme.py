"""Write README.md and RESUME_BULLETS.md from the final metric files, so every figure quoted is the real one."""
from __future__ import annotations

import logging

import pandas as pd

from credit_risk.config import ROOT, load_config, setup_logging
from credit_risk.io import read_json

log = logging.getLogger(__name__)
REPO = "https://github.com/Ani1804/Credit-Portfolio-Risk-Pricing-Engine"


def usd(v: float) -> str:
    """Compact dollars."""
    a = abs(v)
    s = f"{a / 1e9:.2f}B" if a >= 1e9 else f"{a / 1e6:.1f}M" if a >= 1e6 else f"{a:,.0f}"
    return f"{'-' if v < 0 else ''}${s}"


def main() -> None:
    """Fill the README template."""
    setup_logging()
    cfg = load_config()
    mt = cfg.paths.metrics
    pdm, lgd = read_json(mt / "pd_metrics.json"), read_json(mt / "lgd_metrics.json")
    el, pr = read_json(mt / "expected_loss.json"), read_json(mt / "pricing.json")
    mc, ifrs = read_json(mt / "montecarlo.json"), read_json(mt / "ifrs9.json")
    surv, st = read_json(mt / "survival_metrics.json"), read_json(mt / "stress.json")
    smp = read_json(mt / "sample_summary.json")
    scen = pd.read_csv(mt / "stress_scenarios.csv")
    allr = scen[scen["grade"] == "ALL"].set_index("scenario")
    g, sc = pdm["gbm"], pdm["scorecard"]
    n_test = g["test"]["n"]
    base_el, sev_el = allr.loc["baseline", "el_rate"], allr.loc["severe", "el_rate"]
    var999 = mc["scenarios"]["baseline"]["var_0.999"]
    var_sev = mc["scenarios"]["severe"]["var_0.999"]
    lc, ours = pr["lc_policy"]["realised_raroc"], pr["our_policy"]["realised_raroc"]
    sample_note = " (development sample)" if cfg.dev_mode else ""
    pitch = (
        "I built an end-to-end consumer credit risk system on the public Lending Club loan book (2.26 million loans, 2007 to 2018). "
        "Loan-level models for probability of default, loss given default and exposure at default feed expected loss, risk-based "
        "pricing with RAROC, IFRS 9 provisions, Basel capital and macro stress tests. Everything is trained on origination data only and "
        "judged out of time: train on 2007 to 2013 vintages, tune on 2014, test on 2015. The web app runs the trained models in the browser."
    )
    readme = f"""# Credit Portfolio Risk and Pricing Engine

{pitch}

**Live demo:** [ani1804.github.io/Credit-Portfolio-Risk-Pricing-Engine](https://ani1804.github.io/Credit-Portfolio-Risk-Pricing-Engine/) · **Source:** [{REPO.split('github.com/')[1]}]({REPO})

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

## Headline results{sample_note}

Out-of-time test on {n_test:,} loans issued in 2015, which the models never saw.

| Measure | Result |
|---|---|
| PD discrimination (LightGBM) | AUC {g['test']['auc']:.3f}, Gini {g['test']['gini']:.3f}, KS {g['test']['ks']:.3f} (scorecard AUC {sc['test']['auc']:.3f}) |
| PD calibration | mean predicted {g['test']['mean_pred']:.2%} vs observed {g['test']['observed']:.2%} |
| LGD error (MAE) | {lgd['test']['mae_model']:.4f} two-stage vs {lgd['test']['mae_grade_benchmark']:.4f} grade average; mean LGD {lgd['mean_lgd_observed']:.1%} |
| Expected vs realised loss | {usd(el['portfolio_el'])} predicted vs {usd(el['realised_loss'])} realised ({el['el_vs_realised_rel']:+.1%}) |
| Pricing policy | approving only loans whose Lending Club rate covers my break-even APR moves realised RAROC from {lc:.1%} to {ours:.1%} ({pr['raroc_uplift_pp']:+.1f} pp); {pr['share_underpriced']:.0%} of loans are priced below break-even |
| Stressed loss rate | {base_el:.1%} baseline, {allr.loc['adverse', 'el_rate']:.1%} adverse (+3 pp unemployment), {sev_el:.1%} severe (+6 pp) |
| 99.9% credit VaR (one year) | {usd(var999)} baseline, {usd(var_sev)} severe |
| IFRS 9 ECL on the open book | {usd(ifrs['total_ecl'])} on {usd(ifrs['total_exposure'])} exposure |
| Survival timing | Cox concordance {surv['c_index_test']:.3f} on the test vintage |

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
- One economic cycle (2007 to 2018) supports the stress sensitivity, and on the full data it is small ({st['satellite']['b_used']:.3f} on the logit scale per point of unemployment), so the severe scenario raises losses only modestly.
- Survival timing under-predicts the riskiest grades (D to G) at month 36; the level is anchored to the calibrated PD, so loss figures are unaffected, but the monthly path for those grades is approximate.
- The two-stage LGD model does not beat the grade average on test MAE, so the grade average is used downstream.
- The policy comparison selects which loans to approve on realised outcomes; it does not re-price loans or model borrower response. Realised RAROC is negative for the whole 2015 book under the configured 4.5% funding and 2% operating cost, so the comparison is about improvement, not absolute profit.
- Predicted loss under-shoots the riskiest 2015 grades, a vintage-drift effect the validation report documents.

## With more time

- Add behavioural data for staging and a competing-risk prepayment model.
- Re-price with an elasticity model and simulate borrower response.
- Fit the stress model across more than one cycle and monitor drift quarterly.

Built by Anirudh Sriram.
"""
    (ROOT / "README.md").write_text(readme)
    bullets = f"""# Resume bullets

- Built an end-to-end credit risk engine on 2.26M Lending Club loans (PD, LGD, EAD, expected loss, IFRS 9, Basel capital) with leakage-controlled features and out-of-time validation; LightGBM PD model reached test AUC {g['test']['auc']:.3f} (Gini {g['test']['gini']:.3f}) and predicted portfolio loss within {abs(el['el_vs_realised_rel']):.0%} of realised 2015 losses.
- Designed a RAROC-based pricing and approval policy that identified {pr['share_underpriced']:.0%} of loans priced below break-even and improved realised risk-adjusted return from {lc:.1%} to {ours:.1%} versus Lending Club's own approvals; solved break-even APR per loan with a root finder and Basel IRB capital.
- Ran macro stress tests and a Vasicek Monte Carlo credit VaR (loss rate {base_el:.1%} to {sev_el:.1%} under a +6 pp unemployment shock, 99.9% VaR {usd(var999)}), and shipped a static Next.js app whose in-browser pricer runs the trained trees with parity tests against Python.
"""
    (ROOT / "RESUME_BULLETS.md").write_text(bullets)
    log.info("wrote README.md and RESUME_BULLETS.md; satellite b=%.3f; sample rows %s", st["satellite"]["b_used"], smp["total"]["rows"])


if __name__ == "__main__":
    main()
