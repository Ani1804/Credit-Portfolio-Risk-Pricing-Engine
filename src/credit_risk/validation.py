"""Phase 13: model validation report (reports/model_validation_report.md). All numbers come from artifacts and metrics JSON."""
from __future__ import annotations

import logging
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import binomtest, chi2

from credit_risk import plotting as P
from credit_risk.capital import capital_requirement
from credit_risk.config import Config, load_config, setup_logging
from credit_risk.features import load_matrices
from credit_risk.io import read_json, read_parquet, write_json
from credit_risk.metrics import auc, calibration_table, gini, ks_stat, psi, psi_status

log = logging.getLogger(__name__)


def hosmer_lemeshow(y: np.ndarray, p: np.ndarray, groups: int = 10) -> tuple[float, float]:
    """Hosmer-Lemeshow chi-square statistic and p-value (groups-2 degrees of freedom)."""
    t = calibration_table(y, p, groups)
    obs, exp, n = t["observed"] * t["n"], t["expected"] * t["n"], t["n"]
    stat = float((((obs - exp) ** 2) / (exp * (1 - exp / n))).sum())
    return stat, float(1 - chi2.cdf(stat, groups - 2))


def binomial_by_band(y: np.ndarray, p: np.ndarray, bands: int = 10) -> pd.DataFrame:
    """Two-sided binomial test of observed defaults against mean predicted PD per PD decile."""
    t = calibration_table(y, p, bands)
    rows = []
    for r in t.itertuples():
        k = int(round(r.observed * r.n))
        pv = binomtest(k, int(r.n), float(np.clip(r.expected, 1e-6, 1 - 1e-6))).pvalue
        rows.append({"band": int(r.bin) + 1, "n": int(r.n), "expected": r.expected, "observed": r.observed, "p_value": pv, "reject_5pct": pv < 0.05})
    return pd.DataFrame(rows)


def sensitivity(cfg: Config, factor: float) -> dict[str, float]:
    """Scale every PD by `factor`; return portfolio EL and Basel capital on the test book."""
    pr = pd.read_parquet(cfg.paths.artifacts / "pricing_test.parquet")
    p = np.clip(pr["pd"].to_numpy() * factor, 1e-6, 0.9999)
    p12 = np.clip(pr["pd_12m"].to_numpy() * factor, 1e-6, 0.9999)
    el = float((p * pr["lgd"] * pr["ead"]).sum())
    cap = float((capital_requirement(p12, pr["lgd"].to_numpy(), cfg.finance.basel_confidence) * pr["ead_12m"]).sum())
    return {"factor": factor, "el": el, "capital": cap}


SKIP_TOPICS = ("UI:", "design skill", "shadcn", "diagram", "Dev-only", "Local planning", "Push to origin", "kaggle", "Python 3.11", "Synthetic mode",
               "_mock", "Final run uses", "Web data from")


def decisions_table() -> list[str]:
    """Rows of DECISIONS.md rendered as bullets (assumptions and limitations)."""
    from credit_risk.config import ROOT

    out = []
    for line in (ROOT / "DECISIONS.md").read_text().splitlines():
        if line.startswith("| 20"):
            c = [x.strip() for x in line.strip("|").split("|")]
            if any(k in c[1] for k in SKIP_TOPICS):
                continue
            out.append(f"- {c[1]}. *Reason:* {c[2]}")
    return out


def run(cfg: Config) -> dict[str, Any]:
    """Build every validation metric and write the report."""
    P.style()
    data = load_matrices(cfg)
    m = read_json(cfg.paths.metrics / "pd_metrics.json")
    gbm_m = read_json(cfg.paths.metrics / "pd_gbm_metrics.json")
    lgd_m = read_json(cfg.paths.metrics / "lgd_metrics.json")
    el_m = read_json(cfg.paths.metrics / "expected_loss.json")
    sample = read_json(cfg.paths.metrics / "sample_summary.json")
    surv = read_json(cfg.paths.metrics / "survival_metrics.json")
    pdc = {s: pd.read_parquet(cfg.paths.artifacts / f"pd_gbm_cal_{s}.parquet")["pd_cal"].to_numpy() for s in data}
    raw = {s: read_parquet(cfg.paths.processed / f"{s}.parquet", columns=["issue_year", "grade"]).reset_index(drop=True) for s in data}
    # 4. discrimination by vintage
    vint = []
    for s in data:
        y = data[s][1]
        for yr in sorted(raw[s]["issue_year"].unique()):
            mask = (raw[s]["issue_year"] == yr).to_numpy()
            if mask.sum() > 200 and 0 < y[mask].mean() < 1:
                vint.append({"year": int(yr), "split": s, "n": int(mask.sum()), "auc": auc(y[mask], pdc[s][mask]), "gini": gini(y[mask], pdc[s][mask]),
                             "ks": ks_stat(y[mask], pdc[s][mask]), "predicted": float(pdc[s][mask].mean()), "observed": float(y[mask].mean())})
    vdf = pd.DataFrame(vint)
    # 5. calibration
    yt, pt = data["test"][1], pdc["test"]
    hl_stat, hl_p = hosmer_lemeshow(yt, pt)
    binom = binomial_by_band(yt, pt)
    # 6. stability
    imp = [r["feature"] for r in read_json(cfg.paths.metrics / "shap_importance.json")][:10]
    psis = [{"feature": "calibrated PD score", "psi": psi(pdc["train"], pdc["test"])}]
    for f in imp:
        a, b = data["train"][0][f], data["test"][0][f]
        if str(a.dtype) == "category":
            a, b = a.cat.codes, b.cat.codes
        psis.append({"feature": f, "psi": psi(a.to_numpy(dtype=float), b.to_numpy(dtype=float))})
    for r in psis:
        r["status"] = psi_status(r["psi"])
    # 8. sensitivity
    sens = [sensitivity(cfg, f) for f in (0.8, 1.0, 1.2)]
    res = {"auc_by_vintage": vint, "hosmer_lemeshow": {"stat": hl_stat, "p": hl_p}, "binomial": binom.to_dict("records"), "psi": psis, "sensitivity": sens}
    write_json(res, cfg.paths.metrics / "validation.json")
    fig, ax = plt.subplots(figsize=(6.6, 3.8))
    ax.plot(vdf["year"], vdf["observed"] * 100, color=P.RED, marker="o", label="Observed default rate")
    ax.plot(vdf["year"], vdf["predicted"] * 100, color=P.ACCENT, marker="s", ls="--", label="Predicted (calibrated PD)")
    ax.set_title("Backtest: predicted vs observed default rate by vintage")
    ax.set_xlabel("Issue year")
    ax.set_ylabel("Default rate (%)")
    ax.legend()
    P.save(fig, cfg.paths.figures / "validation_backtest.png")
    L = ["# Model validation report", "",
         "Scope: consumer unsecured term-loan credit risk models (PD, LGD, EAD, expected loss, pricing, IFRS 9, capital, stress). "
         + ("Figures below come from the dev_mode sample." if cfg.dev_mode else "Figures below come from the full development data."), "",
         "## 1. Purpose and scope", "",
         "The models estimate loan-level probability of default, loss given default and exposure at default at origination, and feed "
         "expected loss, risk-based pricing, RAROC, IFRS 9 ECL, Basel IRB-style capital and macro stress tests.", "",
         "## 2. Data and sample", "",
         f"Lending Club accepted loans 2007-2018. Development sample: {cfg.sample.term_months}-month loans issued {cfg.sample.issue_year_min}-{cfg.sample.issue_year_max} "
         f"with a resolved outcome. Rows: train {sample['train']['rows']:,}, validation {sample['valid']['rows']:,}, test {sample['test']['rows']:,}. "
         f"Default rate: train {sample['train']['default_rate']:.2%}, validation {sample['valid']['default_rate']:.2%}, test {sample['test']['default_rate']:.2%}. "
         "Excluded: unresolved loans (kept for IFRS 9), 60-month loans (not matured), post-origination fields and Lending Club's own grade, sub-grade and rate (PD features).", "",
         "## 3. Methodology", "",
         f"PD: a WoE logistic scorecard (benchmark) and a monotone-constrained LightGBM ({gbm_m['best_iteration']} trees, Optuna {gbm_m['optuna']['n_trials']} trials), "
         f"calibrated with {m['gbm']['method']} regression. LGD: two-stage (probability of any recovery, then LGD given recovery); EAD: scheduled amortisation; "
         "lifetime timing: Cox proportional hazards anchored to the calibrated PD; capital: Basel other-retail IRB formula; stress: logit-shift satellite on unemployment.", "",
         "## 4. Discrimination", "", "| Model | Split | AUC | Gini | KS |", "|---|---|---|---|---|"]
    for model, label in (("scorecard", "Scorecard"), ("gbm", "LightGBM")):
        for s in ("train", "valid", "test"):
            x = m[model][s]
            L.append(f"| {label} | {s} | {x['auc']:.3f} | {x['gini']:.3f} | {x['ks']:.3f} |")
    L += ["", "By vintage (LightGBM, calibrated):", "", "| Year | Split | Loans | AUC | Gini | KS |", "|---|---|---|---|---|---|"]
    L += [f"| {r.year} | {r.split} | {r.n:,} | {r.auc:.3f} | {r.gini:.3f} | {r.ks:.3f} |" for r in vdf.itertuples()]
    L += ["", "## 5. Calibration", "",
          f"Test mean predicted PD {m['gbm']['test']['mean_pred']:.2%} against observed {m['gbm']['test']['observed']:.2%} (gap {m['gbm']['test_mean_gap_pp']:+.2f} pp). "
          f"Hosmer-Lemeshow: chi-square {hl_stat:.1f}, p = {hl_p:.3g}.", "",
          "| PD decile | Loans | Expected | Observed | Binomial p | Reject at 5% |", "|---|---|---|---|---|---|"]
    L += [f"| {r.band} | {r.n:,} | {r.expected:.2%} | {r.observed:.2%} | {r.p_value:.3g} | {'yes' if r.reject_5pct else 'no'} |" for r in binom.itertuples()]
    L += ["", "![reliability](figures/pd_reliability_gbm.png)", "",
          "## 6. Stability (PSI, train to test)", "", "Thresholds: below 0.1 stable, 0.1-0.25 monitor, above 0.25 action.", "",
          "| Variable | PSI | Status |", "|---|---|---|"]
    L += [f"| {r['feature']} | {r['psi']:.3f} | {r['status']} |" for r in psis]
    L += ["", "## 7. Backtest", "", "![backtest](figures/validation_backtest.png)", "",
          f"Expected loss versus realised on the 2015 test vintage: {el_m['portfolio_el']:,.0f} against {el_m['realised_loss']:,.0f} ({el_m['el_vs_realised_rel']:+.1%}). "
          f"LGD: mean predicted {lgd_m['test']['mean_pred']:.3f} against observed {lgd_m['test']['mean_obs']:.3f}; model MAE {lgd_m['test']['mae_model']:.4f} against grade benchmark {lgd_m['test']['mae_grade_benchmark']:.4f}. "
          f"Survival: test C-index {surv['c_index_test']:.3f}.", "",
          "## 8. Sensitivity", "", "| PD shift | Expected loss | Basel capital |", "|---|---|---|"]
    L += [f"| {s['factor'] - 1:+.0%} | {s['el']:,.0f} | {s['capital']:,.0f} |" for s in sens]
    L += ["", "## 9. Limitations and assumptions", ""] + decisions_table()
    L += ["- Prepayment is treated as censoring in the survival model and is not modelled in pricing.",
          "- The models use origination information only, so IFRS 9 staging cannot capture deterioration after origination.",
          "- One economic cycle (2007-2018) is available, so macro sensitivity rests on a few vintages.", "",
          "## 10. Monitoring plan", "",
          "- Quarterly: PSI on the score and top-10 features (action above 0.25); AUC and Gini on new vintages once 12 months seasoned.",
          "- Quarterly: observed vs predicted default rate by PD decile with binomial tests; recalibrate if the portfolio gap exceeds 2 pp.",
          "- Annually: re-estimate the satellite sensitivity, LGD by grade and cost assumptions; revalidate before any redevelopment."]
    (cfg.paths.reports / "model_validation_report.md").write_text("\n".join(L) + "\n")
    return res


def main() -> None:
    """Entry point."""
    setup_logging()
    run(load_config())


if __name__ == "__main__":
    main()
