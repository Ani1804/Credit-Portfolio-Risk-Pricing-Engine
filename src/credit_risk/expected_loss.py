"""Phase 7b: loan-level expected loss EL = PD x LGD x EAD, portfolio roll-up and realised-loss check.

Definition used: PD is the calibrated lifetime (36-month) default probability, LGD the combined
two-stage model (or the grade benchmark if it is more accurate), and EAD per config `el.ead_basis`
(`12m` = average scheduled balance after payments 1-12; `default_timing` = scheduled balance at the
mean observed default month of the loan's grade).
"""
from __future__ import annotations

import logging
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from credit_risk import plotting as P
from credit_risk.config import Config, load_config, setup_logging
from credit_risk.ead import ead_12m, scheduled_balance
from credit_risk.io import read_json, read_parquet, write_json, write_parquet
from credit_risk.lgd import ead_at_default, recovery_rate

log = logging.getLogger(__name__)


def expected_loss(pd_: np.ndarray, lgd: np.ndarray, ead: np.ndarray) -> np.ndarray:
    """Loan-level expected loss (currency)."""
    return np.asarray(pd_) * np.asarray(lgd) * np.asarray(ead)


def default_month(issue_d: pd.Series, last_pymnt_d: pd.Series, term: int) -> np.ndarray:
    """Payment month of default: months from issue to last payment, in [1, term]."""
    i, l_ = pd.to_datetime(issue_d), pd.to_datetime(last_pymnt_d)
    k = (l_.dt.year - i.dt.year) * 12 + (l_.dt.month - i.dt.month)
    return np.clip(k.fillna(term // 2).to_numpy(dtype=float), 1, term)


def build_el_table(cfg: Config, split: str = "test") -> pd.DataFrame:
    """Score a split with PD, LGD and EAD and attach realised outcomes."""
    term = cfg.sample.term_months
    d = read_parquet(cfg.paths.processed / f"{split}.parquet").reset_index(drop=True)
    pdc = pd.read_parquet(cfg.paths.artifacts / f"pd_gbm_cal_{split}.parquet")
    lg = pd.read_parquet(cfg.paths.artifacts / f"lgd_{split}.parquet")
    lgd_m = read_json(cfg.paths.metrics / "lgd_metrics.json")
    use_model = lgd_m["model_beats_benchmark"]
    tr = read_parquet(cfg.paths.processed / "train.parquet")
    trd = tr[tr["default"] == 1]
    timing = pd.Series(default_month(trd["issue_d"], trd["last_pymnt_d"], term), index=trd.index).groupby(trd["grade"]).mean()
    out = pd.DataFrame({"id": d["id"], "grade": d["grade"], "issue_year": d["issue_year"], "loan_amnt": d["funded_amnt"],
                        "int_rate": d["int_rate"], "pd": pdc["pd_cal"].to_numpy(),
                        "lgd": (lg["lgd"] if use_model else lg["lgd_benchmark"]).to_numpy(), "default": d["default"]})
    out["ead_12m"] = ead_12m(d["funded_amnt"].to_numpy(), d["int_rate"].to_numpy(), term)
    mo = d["grade"].map(timing).fillna(timing.mean()).to_numpy()
    out["ead_default_timing"] = scheduled_balance(d["funded_amnt"].to_numpy(), d["int_rate"].to_numpy(), term, np.round(mo))
    out["ead"] = out["ead_12m"] if cfg.el.ead_basis == "12m" else out["ead_default_timing"]
    out["el"] = expected_loss(out["pd"], out["lgd"], out["ead"])
    ead_obs = ead_at_default(d["funded_amnt"], d["total_rec_prncp"])
    rr = recovery_rate(d["recoveries"].fillna(0).to_numpy(), d["collection_recovery_fee"].fillna(0).to_numpy(), ead_obs)
    out["ead_observed"] = ead_obs
    out["lgd_observed"] = 1 - rr
    out["realised_loss"] = np.where(d["default"] == 1, ead_obs * (1 - rr), 0.0)
    out["default_month"] = default_month(d["issue_d"], d["last_pymnt_d"], term)
    out["ead_scheduled_at_default"] = scheduled_balance(d["funded_amnt"].to_numpy(), d["int_rate"].to_numpy(), term, out["default_month"].to_numpy())
    return out


def rollup(t: pd.DataFrame) -> pd.DataFrame:
    """Portfolio roll-up by grade: EAD, EL, EL rate, realised loss rate."""
    g = t.groupby("grade").agg(loans=("id", "size"), exposure=("loan_amnt", "sum"), ead=("ead", "sum"), el=("el", "sum"),
                               realised_loss=("realised_loss", "sum"), pd=("pd", "mean"), lgd=("lgd", "mean"),
                               default_rate=("default", "mean")).reset_index()
    g["el_rate"] = g["el"] / g["exposure"]
    g["realised_rate"] = g["realised_loss"] / g["exposure"]
    return g


def run(cfg: Config) -> dict[str, Any]:
    """Write EL table, roll-up, EAD validation and report."""
    P.style()
    t = build_el_table(cfg, "test")
    write_parquet(t, cfg.paths.artifacts / "el_test.parquet")
    g = rollup(t)
    g.to_csv(cfg.paths.metrics / "el_by_grade.csv", index=False)
    dfl = t[t["default"] == 1]
    ratio = float((dfl["ead_observed"] / dfl["ead_scheduled_at_default"].clip(lower=1)).median())
    res: dict[str, Any] = {"ead_basis": cfg.el.ead_basis}
    for basis in ("ead_12m", "ead_default_timing"):
        el = float(expected_loss(t["pd"], t["lgd"], t[basis]).sum())
        res[basis] = {"portfolio_el": el, "el_rate": el / float(t["loan_amnt"].sum())}
    realised = float(t["realised_loss"].sum())
    el = float(t["el"].sum())
    res.update({"portfolio_el": el, "realised_loss": realised, "exposure": float(t["loan_amnt"].sum()),
                "el_rate": el / float(t["loan_amnt"].sum()), "realised_rate": realised / float(t["loan_amnt"].sum()),
                "el_vs_realised_rel": el / realised - 1, "ead_obs_over_scheduled_median": ratio,
                "within_25pct": bool(abs(el / realised - 1) <= 0.25)})
    log.info("EL %.0f vs realised %.0f (%.1f%%), EAD obs/sched %.2f", el, realised, 100 * res["el_vs_realised_rel"], ratio)
    write_json(res, cfg.paths.metrics / "expected_loss.json")
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    x = np.arange(len(g))
    ax.bar(x - 0.2, g["el_rate"] * 100, 0.4, color=P.ACCENT, label="Predicted EL rate")
    ax.bar(x + 0.2, g["realised_rate"] * 100, 0.4, color=P.RED, label="Realised loss rate")
    ax.set_xticks(x, g["grade"])
    ax.set_title("Predicted expected loss tracks realised loss by grade (2015 vintage)")
    ax.set_xlabel("Lending Club grade")
    ax.set_ylabel("Loss rate (% of funded amount)")
    ax.legend()
    P.save(fig, cfg.paths.figures / "el_vs_realised_by_grade.png")
    lines = ["# Expected loss", "",
             "EL = PD x LGD x EAD, with PD the calibrated lifetime (36-month) default probability and EAD per "
             f"`el.ead_basis = {cfg.el.ead_basis}`.", "",
             f"Test portfolio: exposure {res['exposure']:,.0f}, predicted EL {el:,.0f} ({res['el_rate']:.2%}), realised loss "
             f"{realised:,.0f} ({res['realised_rate']:.2%}); predicted is {res['el_vs_realised_rel']:+.1%} vs realised.", "",
             f"Alternative EAD basis ({'default_timing' if cfg.el.ead_basis == '12m' else '12m'}): EL rate "
             f"{res['ead_default_timing' if cfg.el.ead_basis == '12m' else 'ead_12m']['el_rate']:.2%}.",
             f"Observed EAD at default is {ratio:.2f}x the scheduled balance at the default month (median).", "",
             "| Grade | Loans | EL rate | Realised rate | Mean PD | Mean LGD |", "|---|---|---|---|---|---|"]
    lines += [f"| {r.grade} | {r.loans:,} | {r.el_rate:.2%} | {r.realised_rate:.2%} | {r.pd:.2%} | {r.lgd:.1%} |" for r in g.itertuples()]
    lines += ["", "![el](figures/el_vs_realised_by_grade.png)"]
    (cfg.paths.reports / "expected_loss.md").write_text("\n".join(lines) + "\n")
    return res


def main() -> None:
    """Entry point."""
    setup_logging()
    run(load_config())


if __name__ == "__main__":
    main()
