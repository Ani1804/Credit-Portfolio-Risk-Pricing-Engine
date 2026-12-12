"""Phase 12.3: Vasicek one-factor Monte Carlo credit VaR (one-year horizon, per scenario, common random numbers)."""
from __future__ import annotations

import logging
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import norm

from credit_risk import plotting as P
from credit_risk.capital import asset_correlation, capital_requirement
from credit_risk.config import Config, load_config, setup_logging
from credit_risk.io import read_json, write_json
from credit_risk.stress import stressed_pd

log = logging.getLogger(__name__)
CHUNK = 250


def conditional_pd(pd_: np.ndarray, rho: np.ndarray, z: np.ndarray) -> np.ndarray:
    """Vasicek conditional PD: Phi((Phi^-1(PD) - sqrt(R) Z) / sqrt(1-R)); z shape (s,), result (s, n)."""
    p = np.clip(pd_, 1e-6, 1 - 1e-6)
    return norm.cdf((norm.ppf(p)[None, :] - np.sqrt(rho)[None, :] * z[:, None]) / np.sqrt(1 - rho)[None, :])


def simulate(pd_: np.ndarray, rho: np.ndarray, weight: np.ndarray, z: np.ndarray, u: np.ndarray) -> np.ndarray:
    """Loss per simulation: sum of EAD*LGD over loans with U < conditional PD."""
    cp = conditional_pd(pd_, rho, z)
    return ((u < cp).astype(np.float32) @ weight.astype(np.float32)).astype(float)


def risk_stats(losses: np.ndarray, el: float) -> dict[str, float]:
    """Mean, VaR at several confidence levels, ES(99%) and unexpected loss."""
    q = {f"var_{c}": float(np.quantile(losses, c)) for c in (0.95, 0.99, 0.995, 0.999)}
    tail = losses[losses >= np.quantile(losses, 0.99)]
    return {"mean": float(losses.mean()), "analytic_el": el, **q, "es_99": float(tail.mean()), "unexpected_loss_999": q["var_0.999"] - float(losses.mean())}


def run(cfg: Config) -> dict[str, Any]:
    """Simulate losses for each scenario on a loan sample and compare with analytic EL and Basel capital."""
    P.style()
    sat = read_json(cfg.paths.metrics / "stress.json")["satellite"]
    b = sat["b_used"]
    pr = pd.read_parquet(cfg.paths.artifacts / "pricing_test.parquet")
    n_total = len(pr)
    pr = pr.sample(n=min(cfg.montecarlo.loan_sample, n_total), random_state=cfg.random_state).reset_index(drop=True)
    scale = n_total / len(pr)
    w = (pr["ead_12m"] * pr["lgd"]).to_numpy()
    base_pd = pr["pd_12m"].to_numpy()
    rho = np.full(len(pr), cfg.montecarlo.asset_correlation) if cfg.montecarlo.asset_correlation else asset_correlation(np.clip(base_pd, 3e-4, 0.9999))
    n_sims = cfg.montecarlo.n_sims
    rng = np.random.default_rng(cfg.random_state)
    scen = cfg.stress.scenarios
    pds = {s: stressed_pd(base_pd, b, shock) for s, shock in scen.items()}
    losses = {s: np.empty(n_sims) for s in scen}
    for lo in range(0, n_sims, CHUNK):
        hi = min(lo + CHUNK, n_sims)
        z = rng.standard_normal(hi - lo)
        u = rng.random((hi - lo, len(pr)), dtype=np.float32)
        for s in scen:
            losses[s][lo:hi] = simulate(pds[s], rho, w, z, u)
    out: dict[str, Any] = {"n_sims": n_sims, "loans_simulated": int(len(pr)), "loans_total": int(n_total), "scale_factor": scale, "b": b, "scenarios": {}}
    k_total = {}
    for s, shock in scen.items():
        el = float((pds[s] * w).sum())
        st = risk_stats(losses[s], el)
        k = float((pr["ead_12m"] * capital_requirement(pds[s], pr["lgd"].to_numpy(), cfg.finance.basel_confidence)).sum())
        k_total[s] = k
        hist, edges = np.histogram(losses[s] * scale, bins=60)
        out["scenarios"][s] = {"shock_pp": shock, **{k_: v * scale for k_, v in st.items()}, "basel_capital": k * scale,
                               "mean_vs_el_rel": st["mean"] / el - 1, "hist": {"counts": hist.tolist(), "edges": edges.tolist()},
                               "var_minus_el_vs_basel": st["unexpected_loss_999"] / k - 1}
    base = out["scenarios"]["baseline"]
    checks = {"mean_within_3pct": abs(base["mean_vs_el_rel"]) <= 0.03,
              "var_monotone": base["var_0.95"] <= base["var_0.99"] <= base["var_0.995"] <= base["var_0.999"]}
    out["checks"] = checks
    log.info("MC baseline: mean %.0f vs EL (rel %.2f%%), VaR99.9 %.0f, ES99 %.0f; checks %s", base["mean"], 100 * base["mean_vs_el_rel"],
             base["var_0.999"], base["es_99"], checks)
    write_json(out, cfg.paths.metrics / "montecarlo.json")
    fig, ax = plt.subplots(figsize=(7, 3.9))
    for s, col in zip(scen, (P.GREY, P.ACCENT, P.RED), strict=False):
        ax.hist(losses[s] * scale / 1e6, bins=80, histtype="step", color=col, label=s, density=True)
        ax.axvline(out["scenarios"][s]["var_0.999"] / 1e6, color=col, ls=":", lw=1)
    ax.set_title("One-year credit loss distribution by scenario (dotted: 99.9% VaR)")
    ax.set_xlabel("Portfolio loss (USD millions)")
    ax.set_ylabel("Density")
    ax.legend()
    P.save(fig, cfg.paths.figures / "mc_loss_distribution.png")
    sc_rows = pd.read_csv(cfg.paths.metrics / "stress_scenarios.csv")
    allr = sc_rows[sc_rows["grade"] == "ALL"]
    lines = ["# Stress testing and credit VaR", "",
             f"Satellite model: logit-link sensitivity b = {b:.3f} per percentage point of unemployment ({sat['method']}; 95% CI "
             f"{sat['ci'][0]:.3f} to {sat['ci'][1]:.3f}, {sat['n_quarters']} vintage quarters).", "",
             "| Scenario | Shock (pp) | EL rate | Capital | RAROC |", "|---|---|---|---|---|"]
    lines += [f"| {r.scenario} | +{r.shock_pp:g} | {r.el_rate:.2%} | {r.capital:,.0f} | {r.raroc:.1%} |" for r in allr.itertuples()]
    lines += ["", f"Monte Carlo: {n_sims:,} simulations on {len(pr):,} loans" + (f" (scaled x{scale:.2f} to the full test book)" if scale > 1 else "") + ".", "",
              "| Scenario | Mean loss | Analytic EL | 99% VaR | 99.9% VaR | ES 99% | Basel capital |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {s} | {v['mean']:,.0f} | {v['analytic_el'] * 1:,.0f} | {v['var_0.99']:,.0f} | {v['var_0.999']:,.0f} | {v['es_99']:,.0f} | {v['basel_capital']:,.0f} |"
              for s, v in out["scenarios"].items()]
    lines += ["", f"Checks: mean within 3% of analytic EL = {checks['mean_within_3pct']}; VaR increases with confidence = {checks['var_monotone']}.",
              "", "![mc](figures/mc_loss_distribution.png)", "![stress](figures/stress_scenarios.png)"]
    (cfg.paths.reports / "stress.md").write_text("\n".join(lines) + "\n")
    return out


def main() -> None:
    """Entry point."""
    setup_logging()
    run(load_config())


if __name__ == "__main__":
    main()
