"""Phase 8: break-even APR, RAROC, approval frontier and policy comparison.

Per-year economics of a loan with principal L over n months at APR a:
  interest(a)  = (pmt(a) * n - L) / years        (= a * average balance)
  funding+opex = (cost_of_funds + operating_cost) * average balance
  EL_year      = lifetime EL / years
  capital      = K * EAD_12m          (Basel K from capital.py)
  profit(a)    = interest - EL_year - funding - opex
  break-even a : profit(a) = hurdle_rate * capital
  RAROC(a)     = profit(a) / capital
"""
from __future__ import annotations

import logging
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import brentq

from credit_risk import plotting as P
from credit_risk.config import Config, load_config, setup_logging
from credit_risk.ead import annuity_payment, scheduled_balance
from credit_risk.io import read_parquet, write_json
from credit_risk.survival import durations

log = logging.getLogger(__name__)


def avg_balance(principal: float, apr: float, n: int) -> float:
    """Mean scheduled balance over the life (balances at the start of months 1..n)."""
    return float(np.mean(scheduled_balance(principal, apr, n, np.arange(0, n))))


def annual_interest(principal: float, apr: float, n: int) -> float:
    """Scheduled interest per year of life."""
    return (annuity_payment(principal, apr, n) * n - principal) / (n / 12.0)


def annual_profit(principal: float, apr: float, n: int, el_year: float, cost_of_funds: float, opex: float) -> float:
    """Expected annual profit before the capital charge."""
    return annual_interest(principal, apr, n) - el_year - (cost_of_funds + opex) * avg_balance(principal, apr, n)


def raroc(profit: float, capital: float) -> float:
    """Risk-adjusted return on capital = profit / economic capital."""
    return profit / capital


def break_even_apr(principal: float, n: int, el_year: float, capital: float, cost_of_funds: float, opex: float,
                   hurdle: float, lo: float = 0.0, hi: float = 1.0) -> float:
    """Smallest APR with annual_profit(apr) >= hurdle * capital (brentq root; clipped to [lo, hi])."""
    def f(a: float) -> float:
        return annual_profit(principal, a, n, el_year, cost_of_funds, opex) - hurdle * capital

    if f(lo) >= 0:
        return lo
    if f(hi) < 0:
        return hi
    return float(brentq(f, lo, hi, xtol=1e-8))


def run(cfg: Config) -> dict[str, Any]:
    """Price the test book, build the frontier and compare policies on realised outcomes."""
    P.style()
    fin, n = cfg.finance, cfg.sample.term_months
    years = n / 12.0
    el = pd.read_parquet(cfg.paths.artifacts / "el_test.parquet")
    cap = pd.read_parquet(cfg.paths.artifacts / "capital_test.parquet")
    raw = read_parquet(cfg.paths.processed / "test.parquet").reset_index(drop=True)
    t = el.copy()
    t["capital"] = cap["capital"].to_numpy()
    t["k"] = cap["k"].to_numpy()
    t["pd_12m"] = cap["pd_12m"].to_numpy()
    L, r = t["loan_amnt"].to_numpy(), t["int_rate"].to_numpy()
    t["el_year"] = t["el"] / years
    t["avg_balance"] = [avg_balance(l_, a, n) for l_, a in zip(L, r, strict=True)]
    t["profit_year"] = [annual_profit(l_, a, n, e, fin.cost_of_funds, fin.operating_cost) for l_, a, e in zip(L, r, t["el_year"], strict=True)]
    t["raroc"] = t["profit_year"] / t["capital"]
    t["eva_year"] = t["profit_year"] - fin.hurdle_rate * t["capital"]
    t["break_even_apr"] = [break_even_apr(l_, n, e, c, fin.cost_of_funds, fin.operating_cost, fin.hurdle_rate)
                           for l_, e, c in zip(L, t["el_year"], t["capital"], strict=True)]
    t["underpricing_bp"] = (t["break_even_apr"] - t["int_rate"]) * 1e4
    t["underpriced"] = t["underpricing_bp"] > 0
    # realised outcomes
    dur = durations(raw["issue_d"], raw["last_pymnt_d"])
    t["months_on_book"] = dur
    avg_actual = np.array([float(np.mean(scheduled_balance(l_, a, n, np.arange(0, int(m)))) if m > 0 else 0.0) for l_, a, m in zip(L, r, dur, strict=True)])
    cost = (fin.cost_of_funds + fin.operating_cost) * avg_actual * dur / 12.0
    t["realised_profit"] = raw["total_pymnt"].to_numpy() - raw["funded_amnt"].to_numpy() - raw["collection_recovery_fee"].fillna(0).to_numpy() - cost
    t["capital_years"] = t["capital"] * dur / 12.0
    t["realised_eva"] = t["realised_profit"] - fin.hurdle_rate * t["capital_years"]
    t.to_parquet(cfg.paths.artifacts / "pricing_test.parquet")

    g = t.groupby("grade").agg(loans=("id", "size"), lc_apr=("int_rate", "mean"), break_even=("break_even_apr", "mean"),
                               underpricing_bp=("underpricing_bp", "mean"), share_underpriced=("underpriced", "mean"),
                               raroc=("raroc", "mean"), exp_profit=("profit_year", "sum"), capital=("capital", "sum")).reset_index()
    g["portfolio_raroc"] = g["exp_profit"] / g["capital"]
    g.to_csv(cfg.paths.metrics / "pricing_by_grade.csv", index=False)

    # approval frontier: sort by our PD, sweep the approval rate
    s = t.sort_values("pd").reset_index(drop=True)
    N = len(s)
    rates = np.unique(np.round(np.linspace(0.10, 1.0, 100) * N).astype(int))
    cum = lambda c: np.cumsum(s[c].to_numpy())  # noqa: E731
    c_eva, c_prof, c_cap = cum("eva_year"), cum("profit_year"), cum("capital")
    c_def, c_real_eva = cum("default"), cum("realised_eva")
    c_real_prof, c_capy = cum("realised_profit"), cum("capital_years")
    frontier = []
    for m in rates:
        i = m - 1
        frontier.append({"approval_rate": m / N, "pd_cutoff": float(s["pd"].iloc[i]), "expected_eva": float(c_eva[i]),
                         "expected_profit": float(c_prof[i]), "raroc": float(c_prof[i] / c_cap[i]),
                         "default_rate": float(c_def[i] / m), "realised_eva": float(c_real_eva[i]),
                         "realised_raroc": float(c_real_prof[i] / c_capy[i])})
    fr = pd.DataFrame(frontier)
    opt = fr.loc[fr["expected_profit"].idxmax()]  # profit-maximising cutoff (EL, funding and opex deducted)
    cutoff_pd = float(opt["pd_cutoff"])
    # policy comparison on realised outcomes (same loans, same LC pricing; we only choose whom to approve)
    ours_pd = t[t["pd"] <= cutoff_pd]
    ours = t[~t["underpriced"]]  # price discipline: approve only if the offered APR covers our break-even APR
    def real(d: pd.DataFrame) -> dict[str, float]:
        return {"loans": int(len(d)), "realised_profit": float(d["realised_profit"].sum()),
                "realised_raroc": float(d["realised_profit"].sum() / d["capital_years"].sum()),
                "realised_eva": float(d["realised_eva"].sum()), "default_rate": float(d["default"].mean()),
                "expected_raroc": float(d["profit_year"].sum() / d["capital"].sum())}
    lc_pol, our_pol, pd_pol = real(t), real(ours), real(ours_pd)
    uplift = (our_pol["realised_raroc"] - lc_pol["realised_raroc"]) / abs(lc_pol["realised_raroc"])  # relative to |base|
    uplift_pp = 100 * (our_pol["realised_raroc"] - lc_pol["realised_raroc"])
    res = {"pd_cutoff": cutoff_pd, "optimal_approval_rate": float(opt["approval_rate"]), "lc_policy": lc_pol, "our_policy": our_pol, "pd_cutoff_policy": pd_pol,
           "raroc_uplift": uplift, "raroc_uplift_pp": uplift_pp, "share_underpriced": float(t["underpriced"].mean()),
           "mean_underpricing_bp": float(t["underpricing_bp"].mean()), "frontier": frontier,
           "cost_of_funds": fin.cost_of_funds, "operating_cost": fin.operating_cost, "hurdle_rate": fin.hurdle_rate}
    write_json(res, cfg.paths.metrics / "pricing.json")
    log.info("policy: approve %.0f%% (APR >= break-even); realised RAROC %.3f vs LC %.3f; uplift %s", 100 * our_pol["loans"] / N,
             our_pol["realised_raroc"], lc_pol["realised_raroc"], f"{uplift:.1%}")

    fig, ax = plt.subplots(figsize=(6.6, 3.9))
    x = np.arange(len(g))
    ax.bar(x - 0.2, g["lc_apr"] * 100, 0.4, color=P.GREY, label="Lending Club APR")
    ax.bar(x + 0.2, g["break_even"] * 100, 0.4, color=P.ACCENT, label="Break-even APR (our model)")
    ax.set_xticks(x, g["grade"])
    ax.set_title("Break-even APR against Lending Club pricing, by grade")
    ax.set_xlabel("Lending Club grade")
    ax.set_ylabel("APR (%)")
    ax.legend()
    P.save(fig, cfg.paths.figures / "pricing_apr_by_grade.png")
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.6))
    for ax, col, lab in zip(axes, ("expected_profit", "raroc", "default_rate"),
                            ("Expected annual profit (USD)", "Portfolio RAROC", "Default rate"), strict=True):
        ax.plot(fr["approval_rate"] * 100, fr[col], color=P.ACCENT)
        ax.axvline(opt["approval_rate"] * 100, color=P.RED, ls="--", lw=1)
        ax.set_xlabel("Approval rate (% of applicants, lowest PD first)")
        ax.set_ylabel(lab)
    fig.suptitle(f"Approval frontier: profit peaks at {opt['approval_rate']:.0%} approval (PD cutoff {cutoff_pd:.1%})", fontsize=10, fontweight="bold")
    P.save(fig, cfg.paths.figures / "pricing_frontier.png")
    lines = ["# Pricing, RAROC and approval policy", "",
             f"Costs: funding {fin.cost_of_funds:.1%}, operating {fin.operating_cost:.1%}, hurdle {fin.hurdle_rate:.0%} on Basel capital. "
             "Break-even APR solved per loan with a Brent root finder.", "",
             f"**Headline:** approving only loans whose Lending Club APR covers our break-even APR ({our_pol['loans'] / N:.0%} of the 2015 book) "
             f"changes realised risk-adjusted return (RAROC) from {lc_pol['realised_raroc']:.1%} (approve everything Lending Club approved) to "
             f"**{our_pol['realised_raroc']:.1%}**, an improvement of {uplift_pp:+.1f} pp ({uplift:+.0%} relative to the size of the base figure).",
             "", f"{res['share_underpriced']:.0%} of loans are priced below our break-even APR (mean gap {res['mean_underpricing_bp']:+.0f} bp).", "",
             "| Grade | Loans | LC APR | Break-even APR | Gap (bp) | Underpriced | Expected RAROC |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {r.grade} | {r.loans:,} | {r.lc_apr:.2%} | {r.break_even:.2%} | {r.underpricing_bp:+.0f} | {r.share_underpriced:.0%} | {r.portfolio_raroc:.1%} |" for r in g.itertuples()]
    lines += ["", "| Policy | Loans | Realised profit | Realised RAROC | Default rate |", "|---|---|---|---|---|",
              f"| Approve all (LC) | {lc_pol['loans']:,} | {lc_pol['realised_profit']:,.0f} | {lc_pol['realised_raroc']:.1%} | {lc_pol['default_rate']:.1%} |",
              f"| APR >= break-even (ours) | {our_pol['loans']:,} | {our_pol['realised_profit']:,.0f} | {our_pol['realised_raroc']:.1%} | {our_pol['default_rate']:.1%} |",
              f"| PD <= {cutoff_pd:.1%} (profit-max cutoff) | {pd_pol['loans']:,} | {pd_pol['realised_profit']:,.0f} | {pd_pol['realised_raroc']:.1%} | {pd_pol['default_rate']:.1%} |",
              "", "![apr](figures/pricing_apr_by_grade.png)", "![frontier](figures/pricing_frontier.png)"]
    (cfg.paths.reports / "pricing.md").write_text("\n".join(lines) + "\n")
    return res


def main() -> None:
    """Entry point."""
    setup_logging()
    run(load_config())


if __name__ == "__main__":
    main()
