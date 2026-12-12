"""Phase 12.1-12.2: macro satellite model and scenario results.

Satellite: vintage-quarter default rates vs the change in unemployment over the loan life, fitted as a
quasi-binomial GLM with the model's own PD as an offset:
    logit(DR_q) = logit(PD_q) + a + b * dUNRATE_q
so b is the macro sensitivity *beyond* what the origination model already explains.
Stressed PD per loan: logit(PD_s) = logit(PD) + b * shock (shock in unemployment percentage points).
"""
from __future__ import annotations

import logging
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm

from credit_risk import plotting as P
from credit_risk.capital import capital_requirement
from credit_risk.config import Config, load_config, setup_logging
from credit_risk.io import read_parquet, write_json

log = logging.getLogger(__name__)


def logit(p: np.ndarray) -> np.ndarray:
    """Logit with clipping."""
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def stressed_pd(pd_: np.ndarray, b: float, shock_pp: float) -> np.ndarray:
    """Shift PD on the logit scale by b * shock."""
    return 1 / (1 + np.exp(-(logit(pd_) + b * shock_pp)))


def life_change(macro: pd.DataFrame, issue_month: pd.Timestamp, term: int) -> float:
    """Mean unemployment over the loan life minus unemployment at issue."""
    m = macro.set_index(pd.to_datetime(macro["date"]).dt.to_period("M").dt.to_timestamp())["unrate"]
    start = issue_month.to_period("M").to_timestamp()
    window = m[(m.index >= start) & (m.index <= start + pd.DateOffset(months=term))]
    return float(window.mean() - m.loc[start]) if len(window) and start in m.index else np.nan


def build_panel(cfg: Config) -> pd.DataFrame:
    """Vintage-quarter panel across all development loans."""
    macro = read_parquet(cfg.paths.interim / "macro.parquet")
    frames = []
    for s in ("train", "valid", "test"):
        d = read_parquet(cfg.paths.processed / f"{s}.parquet", columns=["issue_d", "default", "fico_range_low", "fico_range_high"])
        d["pd"] = pd.read_parquet(cfg.paths.artifacts / f"pd_gbm_cal_{s}.parquet")["pd_cal"].to_numpy()
        frames.append(d)
    d = pd.concat(frames, ignore_index=True)
    d["issue_d"] = pd.to_datetime(d["issue_d"])
    d["q"] = d["issue_d"].dt.to_period("Q")
    d["fico"] = (d["fico_range_low"] + d["fico_range_high"]) / 2
    p = d.groupby("q").agg(n=("default", "size"), defaults=("default", "sum"), mean_pd=("pd", "mean"), fico=("fico", "mean")).reset_index()
    first = p["q"].dt.to_timestamp()
    p["d_unrate"] = [life_change(macro, t + pd.DateOffset(months=1), cfg.sample.term_months) for t in first]
    p["dr"] = p["defaults"] / p["n"]
    return p[p["n"] >= 100].dropna().reset_index(drop=True)


def fit_satellite(panel: pd.DataFrame) -> dict[str, Any]:
    """Quasi-binomial GLM with PD offset. Returns b, CI and diagnostics."""
    endog = np.column_stack([panel["defaults"], panel["n"] - panel["defaults"]])
    X = sm.add_constant(panel[["d_unrate"]])
    res = sm.GLM(endog, X, family=sm.families.Binomial(), offset=logit(panel["mean_pd"].to_numpy())).fit(scale="X2")
    b, se = float(res.params["d_unrate"]), float(res.bse["d_unrate"])
    return {"b": b, "se": se, "ci": [b - 1.96 * se, b + 1.96 * se], "p": float(res.pvalues["d_unrate"]), "a": float(res.params["const"]),
            "n_quarters": int(len(panel)), "significant": bool(res.pvalues["d_unrate"] < 0.05 and b > 0)}


def fallback_elasticity(panel: pd.DataFrame) -> float:
    """Fallback: logit gap of default rates between 2008-09 and 2012-13 vintages per unit of unemployment-life-change gap."""
    yr = panel["q"].dt.year
    hi, lo = panel[yr.isin([2008, 2009])], panel[yr.isin([2012, 2013])]
    if hi.empty or lo.empty:
        return 0.15
    gap_logit = logit(np.array([hi["defaults"].sum() / hi["n"].sum()]))[0] - logit(np.array([lo["defaults"].sum() / lo["n"].sum()]))[0]
    gap_u = hi["d_unrate"].mean() - lo["d_unrate"].mean()
    return float(gap_logit / gap_u) if gap_u > 0 else 0.15


def scenario_table(cfg: Config, b: float) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    """Portfolio EL, capital and RAROC for each scenario on the test book (loan-level frames returned too)."""
    pr = pd.read_parquet(cfg.paths.artifacts / "pricing_test.parquet")
    years = cfg.sample.term_months / 12
    rows, loans = [], {}
    for name, shock in cfg.stress.scenarios.items():
        p_life = stressed_pd(pr["pd"].to_numpy(), b, shock)
        p12 = stressed_pd(pr["pd_12m"].to_numpy(), b, shock)
        el = p_life * pr["lgd"].to_numpy() * pr["ead"].to_numpy()
        k = capital_requirement(p12, pr["lgd"].to_numpy(), cfg.finance.basel_confidence)
        capital = k * pr["ead_12m"].to_numpy()
        profit = pr["profit_year"].to_numpy() + pr["el_year"].to_numpy() - el / years
        df = pd.DataFrame({"grade": pr["grade"], "loan_amnt": pr["loan_amnt"], "el": el, "capital": capital, "profit": profit,
                           "pd": p_life, "pd_12m": p12, "ead": pr["ead"], "ead_12m": pr["ead_12m"], "lgd": pr["lgd"]})
        loans[name] = df
        g = df.groupby("grade").agg(el=("el", "sum"), capital=("capital", "sum"), profit=("profit", "sum"), exposure=("loan_amnt", "sum"))
        for gr, r in g.iterrows():
            rows.append({"scenario": name, "shock_pp": shock, "grade": gr, "el": r.el, "el_rate": r.el / r.exposure,
                         "capital": r.capital, "raroc": r.profit / r.capital})
        rows.append({"scenario": name, "shock_pp": shock, "grade": "ALL", "el": float(df["el"].sum()),
                     "el_rate": float(df["el"].sum() / df["loan_amnt"].sum()), "capital": float(df["capital"].sum()),
                     "raroc": float(df["profit"].sum() / df["capital"].sum())})
    return pd.DataFrame(rows), loans


def run(cfg: Config) -> dict[str, Any]:
    """Fit the satellite, apply scenarios, write tables and a chart."""
    P.style()
    panel = build_panel(cfg)
    sat = fit_satellite(panel)
    used = "satellite"
    b = sat["b"]
    if not sat["significant"]:
        b = fallback_elasticity(panel)
        used = "fallback_2008_09_vs_2012_13"
        log.warning("satellite b=%.3f not significant/positive; using fallback elasticity %.3f", sat["b"], b)
    sat.update({"b_used": b, "method": used})
    scen, _ = scenario_table(cfg, b)
    scen.to_csv(cfg.paths.metrics / "stress_scenarios.csv", index=False)
    allr = scen[scen["grade"] == "ALL"].set_index("scenario")
    write_json({"satellite": sat, "scenarios": allr.reset_index().to_dict("records"),
                "panel": panel.assign(q=panel["q"].astype(str)).to_dict("records")}, cfg.paths.metrics / "stress.json")
    log.info("stress: b=%.3f (%s); EL rate %s", b, used, allr["el_rate"].round(4).to_dict())
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    ax = axes[0]
    ax.scatter(panel["d_unrate"], panel["dr"] * 100, color=P.ACCENT, s=18)
    xs = np.linspace(panel["d_unrate"].min(), panel["d_unrate"].max(), 50)
    ax.plot(xs, 100 * 1 / (1 + np.exp(-(logit(panel["mean_pd"].mean() + 0 * xs) + sat["a"] + b * xs))), color=P.RED)
    ax.set_title("Vintage default rate vs change in unemployment over loan life")
    ax.set_xlabel("Change in US unemployment over the loan life (pp)")
    ax.set_ylabel("Vintage-quarter default rate (%)")
    ax = axes[1]
    ax.bar(allr.index, allr["el_rate"] * 100, color=[P.GREY, P.ACCENT, P.RED][: len(allr)])
    ax.set_title("Portfolio expected loss rate by scenario")
    ax.set_xlabel("Scenario (unemployment shock: " + ", ".join(f"+{v:g}pp" for v in cfg.stress.scenarios.values()) + ")")
    ax.set_ylabel("EL rate (% of funded amount)")
    P.save(fig, cfg.paths.figures / "stress_scenarios.png")
    return {"satellite": sat, "scenarios": allr}


def main() -> None:
    """Entry point."""
    setup_logging()
    run(load_config())


if __name__ == "__main__":
    main()
