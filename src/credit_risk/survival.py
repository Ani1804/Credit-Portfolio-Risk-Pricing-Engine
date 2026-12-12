"""Phase 9: lifetime PD timing via a Cox proportional-hazards model.

The Cox model supplies the *shape* of cumulative default over months 1-36 (cause-specific hazard,
prepayment treated as censoring). Loan-level cumulative PD is anchored to the calibrated lifetime PD:
    PD_i(t) = PD_i_lifetime * F_i(t) / F_i(36)
so that month-36 PD equals the calibrated classifier PD, while timing comes from the survival model.
"""
from __future__ import annotations

import logging
from typing import Any

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from lifelines import CoxPHFitter, KaplanMeierFitter
from lifelines.statistics import proportional_hazard_test
from lifelines.utils import concordance_index

from credit_risk import plotting as P
from credit_risk.config import Config, load_config, setup_logging
from credit_risk.features import load_matrices
from credit_risk.io import read_parquet, write_json
from credit_risk.metrics import psi  # noqa: F401  (kept for module symmetry with validation)

log = logging.getLogger(__name__)
HORIZON = 36
RAW_COVARIATES = ["fico_mid", "dti", "log_annual_inc", "loan_to_income", "revol_util", "acc_open_past_24mths",
                  "unrate_at_issue"]
COVARIATES = ["logit_pd"] + RAW_COVARIATES


def logit(p: np.ndarray) -> np.ndarray:
    """Logit with clipping."""
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def durations(issue_d: pd.Series, last_pymnt_d: pd.Series) -> np.ndarray:
    """Months from issue to last payment, plus one, clipped to [1, 36]."""
    i, l_ = pd.to_datetime(issue_d), pd.to_datetime(last_pymnt_d)
    k = (l_.dt.year - i.dt.year) * 12 + (l_.dt.month - i.dt.month) + 1
    return np.clip(k.fillna(HORIZON).to_numpy(dtype=float), 1, HORIZON)


def covariate_frame(X: pd.DataFrame, pd_cal: np.ndarray, medians: dict[str, float] | None = None) -> tuple[pd.DataFrame, dict[str, float]]:
    """Covariates for the Cox model; missing values filled with train medians."""
    c = pd.DataFrame({"logit_pd": logit(pd_cal)}, index=X.index)
    for f in RAW_COVARIATES:
        c[f] = X[f].astype(float)
    med = medians or {k: float(c[k].median()) for k in COVARIATES}
    return c.fillna(med), med


class SurvivalBundle:
    """Fitted Cox model plus standardisation constants and baseline cumulative hazard."""

    def __init__(self, cph: CoxPHFitter, means: pd.Series, stds: pd.Series, medians: dict[str, float]) -> None:
        self.cph, self.means, self.stds, self.medians = cph, means, stds, medians
        bh = cph.baseline_cumulative_hazard_.iloc[:, 0]
        self.H0 = np.interp(np.arange(1, HORIZON + 1), bh.index.to_numpy(), bh.to_numpy())

    def partial_hazard(self, cov: pd.DataFrame) -> np.ndarray:
        """exp((z - mean) . beta): hazard relative to the baseline (covariates at their fit mean)."""
        z = (cov[COVARIATES] - self.means) / self.stds
        return self.cph.predict_partial_hazard(z).to_numpy()

    def linear_predictor(self, cov: pd.DataFrame) -> np.ndarray:
        """Log relative hazard."""
        return np.log(self.partial_hazard(cov))

    def cum_default(self, cov: pd.DataFrame) -> np.ndarray:
        """Cause-specific cumulative default probability F_i(t), t = 1..36, shape (n, 36)."""
        return 1 - np.exp(-np.outer(self.partial_hazard(cov), self.H0))

    def timing_shape(self, cov: pd.DataFrame) -> np.ndarray:
        """F_i(t) / F_i(36): share of lifetime default occurring by month t, shape (n, 36)."""
        F = self.cum_default(cov)
        return F / np.maximum(F[:, -1:], 1e-12)


def fit_bundle(cov: pd.DataFrame, dur: np.ndarray, event: np.ndarray, penalizer: float = 0.01) -> SurvivalBundle:
    """Fit Cox on standardised covariates."""
    means, stds = cov[COVARIATES].mean(), cov[COVARIATES].std().replace(0, 1)
    z = (cov[COVARIATES] - means) / stds
    z["T"], z["E"] = dur, event
    cph = CoxPHFitter(penalizer=penalizer).fit(z, "T", "E")
    return SurvivalBundle(cph, means, stds, {k: float(cov[k].median()) for k in COVARIATES})


def run(cfg: Config) -> dict[str, Any]:
    """Fit, test concordance, compare with KM by grade, save bundle."""
    P.style()
    data = load_matrices(cfg)
    raw = {s: read_parquet(cfg.paths.processed / f"{s}.parquet").reset_index(drop=True) for s in data}
    pdc = {s: pd.read_parquet(cfg.paths.artifacts / f"pd_gbm_cal_{s}.parquet")["pd_cal"].to_numpy() for s in data}
    cov, dur, ev = {}, {}, {}
    cov["train"], med = covariate_frame(data["train"][0].reset_index(drop=True), pdc["train"])
    cov["test"], _ = covariate_frame(data["test"][0].reset_index(drop=True), pdc["test"], med)
    for s in ("train", "test"):
        dur[s] = durations(raw[s]["issue_d"], raw[s]["last_pymnt_d"])
        ev[s] = raw[s]["default"].to_numpy(dtype=float)
    n = min(cfg.survival.train_rows, len(cov["train"]))
    idx = np.random.default_rng(cfg.random_state).choice(len(cov["train"]), n, replace=False)
    bundle = fit_bundle(cov["train"].iloc[idx], dur["train"][idx], ev["train"][idx])
    lp = bundle.linear_predictor(cov["test"])
    cidx = float(concordance_index(dur["test"], -lp, ev["test"]))
    log.info("Cox: %d train rows, test C-index %.4f", n, cidx)
    ph_viol: list[str] = []
    try:
        sub = np.random.default_rng(cfg.random_state).choice(n, min(20000, n), replace=False)
        cs = cov["train"].iloc[idx].iloc[sub]
        small = fit_bundle(cs, dur["train"][idx][sub], ev["train"][idx][sub])
        zs = ((cs[COVARIATES] - small.means) / small.stds).assign(T=dur["train"][idx][sub], E=ev["train"][idx][sub])
        res = proportional_hazard_test(small.cph, zs, time_transform="rank")
        pv = res.summary["p"]
        ph_viol = [k for k, v in pv.items() if v < 0.01]
        log.warning("proportional hazards p<0.01 for: %s", ph_viol) if ph_viol else log.info("PH test: no violations at the 1 percent level")
    except Exception as exc:  # noqa: BLE001
        log.warning("PH test failed: %s", exc)
    # predicted vs Kaplan-Meier cumulative default by grade (test)
    F = bundle.cum_default(cov["test"])
    grades = sorted(raw["test"]["grade"].unique())
    rows = []
    fig, axes = plt.subplots(2, 4, figsize=(11, 5.2), sharex=True, sharey=True)
    for ax, g in zip(axes.ravel(), grades, strict=False):
        m = (raw["test"]["grade"] == g).to_numpy()
        km = KaplanMeierFitter().fit(dur["test"][m], ev["test"][m])
        t = np.arange(1, HORIZON + 1)
        km_cum = 1 - km.survival_function_at_times(t).to_numpy()
        pred = F[m].mean(0)
        ax.plot(t, km_cum * 100, color=P.RED, label="Kaplan-Meier")
        ax.plot(t, pred * 100, color=P.ACCENT, ls="--", label="Cox predicted")
        ax.set_title(f"Grade {g}")
        rows.append({"grade": g, "n": int(m.sum()), "km_36": float(km_cum[-1]), "pred_36": float(pred[-1]),
                     "diff_pp": float(100 * (pred[-1] - km_cum[-1]))})
    for ax in axes[-1]:
        ax.set_xlabel("Months since origination")
    for ax in axes[:, 0]:
        ax.set_ylabel("Cumulative default (%)")
    axes[0, 0].legend(fontsize=7)
    fig.suptitle("Cox predicted vs Kaplan-Meier cumulative default by grade (2015 test loans)", fontsize=10, fontweight="bold")
    P.save(fig, cfg.paths.figures / "survival_km_vs_cox.png")
    curves = {r["grade"]: {"km": None} for r in rows}
    big = [r for r in rows if r["n"] >= 300]
    res_out = {"c_index_test": cidx, "train_rows": n, "ph_violations": ph_viol, "by_grade": rows,
               "max_abs_diff_pp_grades_n300": max((abs(r["diff_pp"]) for r in big), default=None),
               "coefficients": bundle.cph.params_.to_dict()}
    del curves
    write_json(res_out, cfg.paths.metrics / "survival_metrics.json")
    joblib.dump(bundle, cfg.paths.artifacts / "survival.joblib")
    lines = ["# Lifetime PD (survival)", "",
             f"Cox PH on {n:,} training loans; duration = months from issue to last payment (+1); prepayment is treated as "
             "censoring (limitation: this gives a cause-specific hazard). Loan-level cumulative PD is anchored to the "
             "calibrated lifetime PD and uses the Cox curve for timing only.", "",
             f"Test concordance index: **{cidx:.3f}**. Proportional-hazards violations (p<0.01): {ph_viol or 'none'}.", "",
             "| Grade | Loans | KM cum. default m36 | Cox predicted m36 | Diff (pp) |", "|---|---|---|---|---|"]
    lines += [f"| {r['grade']} | {r['n']:,} | {r['km_36']:.1%} | {r['pred_36']:.1%} | {r['diff_pp']:+.1f} |" for r in rows]
    lines += ["", "![km](figures/survival_km_vs_cox.png)"]
    (cfg.paths.reports / "survival.md").write_text("\n".join(lines) + "\n")
    return res_out


def main() -> None:
    """Entry point."""
    setup_logging()
    # import by package path so pickled classes resolve outside `python -m`
    from credit_risk.survival import run as _run

    _run(load_config())


if __name__ == "__main__":
    main()
