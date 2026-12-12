"""Phase 11: IFRS 9 expected credit loss on the open book (staging + 12m / lifetime ECL).

Simplifications (also in the model-validation limitations):
* PD, LGD and timing come from the origination-only models (no behavioural data).
* The models are 36-month models; for 60-month loans the Cox timing curve is stretched to the loan's term.
* Stage 3 ECL = LGD x current balance (out_prncp), since it is a reporting measure.
"""
from __future__ import annotations

import logging
from typing import Any

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from credit_risk import plotting as P
from credit_risk.config import Config, load_config, setup_logging
from credit_risk.ead import scheduled_balance
from credit_risk.io import read_parquet, write_json
from credit_risk.scoring import load_scorer
from credit_risk.survival import HORIZON, covariate_frame

log = logging.getLogger(__name__)
STAGE2_STATUSES = {"In Grace Period", "Late (16-30 days)", "Late (31-120 days)"}
SICR_MULTIPLE = 3.0


def assign_stage(status: pd.Series, pd_now: np.ndarray, pd_orig: np.ndarray) -> np.ndarray:
    """Stage 3 = Default; Stage 2 = grace / late (30 dpd backstop) or SICR (PD > 3x origination PD); else Stage 1."""
    stage = np.ones(len(status), dtype=int)
    stage[(status.isin(STAGE2_STATUSES) | (pd_now > SICR_MULTIPLE * pd_orig)).to_numpy()] = 2
    stage[(status == "Default").to_numpy()] = 3
    return stage


def timing_cdf(shape: np.ndarray, model_month: np.ndarray) -> np.ndarray:
    """Interpolate the Cox timing shape (share of lifetime default by month, 0..36) at fractional model months."""
    grid = np.arange(0, HORIZON + 1)
    out = np.empty(model_month.shape)
    for i in range(shape.shape[0]):
        out[i] = np.interp(model_month[i], grid, np.concatenate([[0.0], shape[i]]))
    return out


def marginal_pds(pd_life: np.ndarray, shape: np.ndarray, elapsed: np.ndarray, term: np.ndarray, horizon: int) -> np.ndarray:
    """Conditional marginal PD for each of the next `horizon` months given survival to `elapsed`; shape (n, horizon)."""
    t = np.arange(0, horizon + 1)[None, :] + elapsed[:, None]
    mm = np.minimum(t * HORIZON / term[:, None], HORIZON)
    cdf = timing_cdf(shape, mm)
    cum = pd_life[:, None] * cdf
    surv_prev = np.maximum(1 - cum[:, :-1], 1e-9)
    return np.clip(np.diff(cum, axis=1) / surv_prev, 0.0, 1.0)


def ecl_core(pd_life: np.ndarray, shape: np.ndarray, lgd: np.ndarray, balance: np.ndarray, rate: np.ndarray, elapsed: np.ndarray,
             term: np.ndarray, funded: np.ndarray, stage: np.ndarray, horizon_cap: int = 60) -> np.ndarray:
    """ECL per loan. Stage 1 sums the next 12 months, Stage 2 the remaining life, Stage 3 is LGD x balance."""
    n = len(pd_life)
    rem = np.clip(term - elapsed, 1, horizon_cap).astype(int)
    h = int(rem.max())
    mp = marginal_pds(pd_life, shape, elapsed, term, h)
    months = np.arange(1, h + 1)[None, :]
    sched_now = np.maximum(scheduled_balance(funded[:, None], rate[:, None], term[:, None], elapsed[:, None]), 1e-6)
    ead_t = balance[:, None] * scheduled_balance(funded[:, None], rate[:, None], term[:, None], elapsed[:, None] + months - 1) / sched_now
    disc = (1 + rate[:, None] / 12.0) ** (-months)
    in_horizon = months <= np.where(stage == 1, np.minimum(12, rem), rem)[:, None]
    ecl = (mp * lgd[:, None] * ead_t * disc * in_horizon).sum(axis=1)
    return np.where(stage == 3, lgd * balance, ecl) if n else ecl


def run(cfg: Config) -> dict[str, Any]:
    """Score the open book, stage it, compute ECL and coverage."""
    P.style()
    ob = read_parquet(cfg.paths.processed / "open_book.parquet")
    if cfg.dev_mode:
        ob = ob.sample(frac=cfg.dev_sample_frac, random_state=cfg.random_state)
    ob = ob.reset_index(drop=True)
    ob = ob[ob["term_months"].isin([36, 60]) & ob["issue_d"].notna() & ob["grade"].notna()].reset_index(drop=True)
    scorer = load_scorer(cfg)
    bundle = joblib.load(cfg.paths.artifacts / "survival.joblib")
    snap = pd.Timestamp(cfg.data.snapshot_date)
    parts = []
    for lo in range(0, len(ob), 100_000):
        d = ob.iloc[lo:lo + 100_000].reset_index(drop=True)
        sc = scorer.score(d)
        cov, _ = covariate_frame(sc.attrs["X"].reset_index(drop=True), sc["pd"].to_numpy(), bundle.medians)
        shape = bundle.timing_shape(cov)
        issue = pd.to_datetime(d["issue_d"])
        elapsed = ((snap.year - issue.dt.year) * 12 + (snap.month - issue.dt.month)).to_numpy(dtype=float).clip(0)
        term = d["term_months"].to_numpy(dtype=float)
        pd_life, lgd = sc["pd"].to_numpy(), sc["lgd"].to_numpy()
        # remaining-life PD for the SICR test, conditional on surviving to now
        cdf_now = timing_cdf(shape, np.minimum(elapsed * HORIZON / term, HORIZON)[:, None])[:, 0]
        pd_now = np.clip(pd_life * (1 - cdf_now) / np.maximum(1 - pd_life * cdf_now, 1e-9), 0, 1)
        stage = assign_stage(d["loan_status"], pd_now, pd_life)
        bal = d["out_prncp"].fillna(0).to_numpy(dtype=float)
        bal = np.where(bal > 0, bal, scheduled_balance(d["funded_amnt"].to_numpy(), d["int_rate"].to_numpy(), term, elapsed))
        ecl = ecl_core(pd_life, shape, lgd, bal, d["int_rate"].to_numpy(dtype=float), elapsed, term, d["funded_amnt"].to_numpy(dtype=float), stage)
        parts.append(pd.DataFrame({"grade": d["grade"], "stage": stage, "exposure": bal, "ecl": ecl, "pd_life": pd_life,
                                   "pd_now": pd_now, "lgd": lgd, "status": d["loan_status"]}))
    t = pd.concat(parts, ignore_index=True)
    scale = 1 / cfg.dev_sample_frac if cfg.dev_mode else 1.0
    cell = t.groupby(["stage", "grade"]).agg(loans=("ecl", "size"), exposure=("exposure", "sum"), ecl=("ecl", "sum")).reset_index()
    cell["coverage"] = cell["ecl"] / cell["exposure"]
    by_stage = t.groupby("stage").agg(loans=("ecl", "size"), exposure=("exposure", "sum"), ecl=("ecl", "sum")).reset_index()
    by_stage["coverage"] = by_stage["ecl"] / by_stage["exposure"]
    cell.to_csv(cfg.paths.metrics / "ifrs9_by_stage_grade.csv", index=False)
    cov_list = by_stage["coverage"].tolist()
    monotone = all(a < b for a, b in zip(cov_list, cov_list[1:], strict=False))
    res = {"scale_to_full_book": scale, "total_exposure": float(t["exposure"].sum() * scale), "total_ecl": float(t["ecl"].sum() * scale),
           "sicr_loans": int(((t["stage"] == 2) & ~t["status"].isin(STAGE2_STATUSES)).sum()),
           "by_stage": by_stage.to_dict("records"), "coverage_monotone": bool(monotone), "n_scored": int(len(t))}
    write_json(res, cfg.paths.metrics / "ifrs9.json")
    log.info("IFRS9: coverage by stage %s monotone=%s", [round(c, 4) for c in cov_list], monotone)
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    ax.bar(by_stage["stage"].astype(str), by_stage["coverage"] * 100, color=[P.GREY, P.ACCENT, P.RED][: len(by_stage)])
    ax.set_title("ECL coverage rises sharply from Stage 1 to Stage 3")
    ax.set_xlabel("IFRS 9 stage")
    ax.set_ylabel("ECL / exposure (%)")
    P.save(fig, cfg.paths.figures / "ifrs9_coverage.png")
    lines = ["# IFRS 9 expected credit loss", "",
             f"Open book at {cfg.data.snapshot_date}: {len(t):,} loans scored" + (f" (dev sample, results scaled x{scale:.1f})" if cfg.dev_mode else "")
             + f"; exposure {res['total_exposure']:,.0f}, ECL {res['total_ecl']:,.0f} ({res['total_ecl'] / res['total_exposure']:.2%}).", "",
             "Staging: Stage 1 current; Stage 2 in grace / 16-30 / 31-120 days late (30 dpd backstop) or remaining-life PD above "
             f"{SICR_MULTIPLE:.0f}x origination PD ({res['sicr_loans']:,} loans by SICR alone, because origination-only PD cannot deteriorate); "
             "Stage 3 Default status.", "", "| Stage | Loans | Exposure | ECL | Coverage |", "|---|---|---|---|---|"]
    lines += [f"| {int(r.stage)} | {int(r.loans):,} | {r.exposure * scale:,.0f} | {r.ecl * scale:,.0f} | {r.coverage:.2%} |" for r in by_stage.itertuples()]
    lines += ["", "Coverage rises from Stage 1 to Stage 2 to Stage 3." if monotone else "WARNING: coverage is not monotone across stages.",
              "", "![cov](figures/ifrs9_coverage.png)"]
    (cfg.paths.reports / "ifrs9.md").write_text("\n".join(lines) + "\n")
    return res


def main() -> None:
    """Entry point."""
    setup_logging()
    from credit_risk.ifrs9 import run as _run

    _run(load_config())


if __name__ == "__main__":
    main()
