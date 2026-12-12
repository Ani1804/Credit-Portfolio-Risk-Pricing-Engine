"""Phase 10: Basel IRB 'other retail' capital (no maturity adjustment) at the loan level."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd
from scipy.stats import norm

from credit_risk.config import Config, load_config, setup_logging
from credit_risk.io import write_json

log = logging.getLogger(__name__)
PD_FLOOR, PD_CAP = 0.0003, 0.9999


def asset_correlation(pd_: np.ndarray | float) -> np.ndarray | float:
    """Basel other-retail asset correlation: 0.03 for low PD up to 0.16 for high PD."""
    w = (1 - np.exp(-35 * np.asarray(pd_, dtype=float))) / (1 - np.exp(-35))
    return 0.03 * w + 0.16 * (1 - w)


def capital_requirement(pd_: np.ndarray | float, lgd: np.ndarray | float, confidence: float = 0.999) -> np.ndarray | float:
    """K as a fraction of EAD: LGD * [Phi((Phi^-1(PD) + sqrt(R) Phi^-1(q)) / sqrt(1-R)) - PD]."""
    p = np.clip(np.asarray(pd_, dtype=float), PD_FLOOR, PD_CAP)
    r = asset_correlation(p)
    cond = norm.cdf((norm.ppf(p) + np.sqrt(r) * norm.ppf(confidence)) / np.sqrt(1 - r))
    return np.asarray(lgd, dtype=float) * (cond - p)


def rwa(k: np.ndarray | float, ead: np.ndarray | float) -> np.ndarray | float:
    """Risk-weighted assets = 12.5 * K * EAD."""
    return 12.5 * np.asarray(k) * np.asarray(ead)


def pd_12m(cfg: Config, split: str = "test") -> np.ndarray:
    """12-month PD = calibrated lifetime PD times the survival-model share of default occurring by month 12."""
    import joblib

    from credit_risk.features import load_matrices
    from credit_risk.survival import covariate_frame

    data = load_matrices(cfg)
    bundle = joblib.load(cfg.paths.artifacts / "survival.joblib")
    pdc = pd.read_parquet(cfg.paths.artifacts / f"pd_gbm_cal_{split}.parquet")["pd_cal"].to_numpy()
    cov, _ = covariate_frame(data[split][0].reset_index(drop=True), pdc, bundle.medians)
    shape = bundle.timing_shape(cov)
    return pdc * shape[:, 11]


def run(cfg: Config) -> dict:
    """Capital by grade for the test set; writes artifacts/capital_test.parquet."""
    el = pd.read_parquet(cfg.paths.artifacts / "el_test.parquet")
    p12 = pd_12m(cfg, "test")
    out = pd.DataFrame({"id": el["id"], "grade": el["grade"], "pd_12m": p12, "lgd": el["lgd"], "ead_12m": el["ead_12m"]})
    out["k"] = capital_requirement(out["pd_12m"], out["lgd"], cfg.finance.basel_confidence)
    out["capital"] = out["k"] * out["ead_12m"]
    out["rwa"] = rwa(out["k"], out["ead_12m"])
    out.to_parquet(cfg.paths.artifacts / "capital_test.parquet")
    g = out.groupby("grade").agg(ead=("ead_12m", "sum"), capital=("capital", "sum"), rwa=("rwa", "sum"), pd_12m=("pd_12m", "mean")).reset_index()
    g["k_rate"] = g["capital"] / g["ead"]
    g.to_csv(cfg.paths.metrics / "capital_by_grade.csv", index=False)
    tot = {"ead": float(out["ead_12m"].sum()), "capital": float(out["capital"].sum()), "rwa": float(out["rwa"].sum())}
    tot["k_rate"] = tot["capital"] / tot["ead"]
    write_json(tot, cfg.paths.metrics / "capital.json")
    lines = ["# Basel IRB capital", "", "Other-retail formula, no maturity adjustment, 99.9% confidence, 12-month PD (survival-timed) "
             "and 12-month EAD.", "", f"Total EAD {tot['ead']:,.0f}; capital {tot['capital']:,.0f} ({tot['k_rate']:.2%} of EAD); RWA {tot['rwa']:,.0f}.", "",
             "| Grade | EAD | Mean 12m PD | Capital | K rate | RWA |", "|---|---|---|---|---|---|"]
    lines += [f"| {r.grade} | {r.ead:,.0f} | {r.pd_12m:.2%} | {r.capital:,.0f} | {r.k_rate:.2%} | {r.rwa:,.0f} |" for r in g.itertuples()]
    (cfg.paths.reports / "capital.md").write_text("\n".join(lines) + "\n")
    log.info("capital: %.2f%% of EAD, RWA %.0f", 100 * tot["k_rate"], tot["rwa"])
    return tot


def main() -> None:
    """Entry point."""
    setup_logging()
    run(load_config())


if __name__ == "__main__":
    main()
