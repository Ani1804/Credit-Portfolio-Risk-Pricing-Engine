"""Phase 2: target definition, development sample and out-of-time splits."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from credit_risk.config import Config, load_config, setup_logging
from credit_risk.io import read_parquet, write_json, write_parquet

log = logging.getLogger(__name__)

DEFAULT_STATUSES = {"Charged Off", "Default", "Does not meet the credit policy. Status:Charged Off"}
PAID_STATUSES = {"Fully Paid", "Does not meet the credit policy. Status:Fully Paid"}
OPEN_STATUSES = {"Current", "In Grace Period", "Late (16-30 days)", "Late (31-120 days)", "Default"}


def add_target(df: pd.DataFrame) -> pd.DataFrame:
    """Add `default` (1/0) for resolved loans and NaN for unresolved ones."""
    out = df.copy()
    target = np.full(len(out), np.nan, dtype="float32")
    target[out["loan_status"].isin(DEFAULT_STATUSES).to_numpy()] = 1.0
    target[out["loan_status"].isin(PAID_STATUSES).to_numpy()] = 0.0
    out["default"] = target
    return out


def assign_split(issue_year: pd.Series, cfg: Config) -> pd.Series:
    """Label rows train/valid/test by issue year (out-of-time); other years -> 'none'."""
    s = cfg.split
    split = pd.Series("none", index=issue_year.index, dtype="object")
    split[issue_year.between(*s.train_years)] = "train"
    split[issue_year.between(*s.valid_years)] = "valid"
    split[issue_year.between(*s.test_years)] = "test"
    return split


def build_sample(df: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Development sample: configured term, issue-year window, resolved status only."""
    d = add_target(df)
    smp = cfg.sample
    mask = (
        (d["term_months"] == smp.term_months)
        & d["issue_year"].between(smp.issue_year_min, smp.issue_year_max)
        & d["default"].notna()
    )
    d = d.loc[mask].copy()
    d["split"] = assign_split(d["issue_year"], cfg)
    d = d[d["split"] != "none"]
    return d


def summarize(d: pd.DataFrame) -> dict:
    """Row counts and default rate per split."""
    out = {}
    for name in ("train", "valid", "test"):
        g = d[d["split"] == name]
        out[name] = {"rows": int(len(g)), "default_rate": float(g["default"].mean()) if len(g) else None,
                     "years": sorted(int(y) for y in g["issue_year"].unique())}
    out["total"] = {"rows": int(len(d)), "default_rate": float(d["default"].mean())}
    return out


def main() -> None:
    """Entry point: python -m credit_risk.clean."""
    setup_logging()
    cfg = load_config()
    raw = read_parquet(cfg.paths.interim / "loans.parquet")
    raw["issue_d"] = pd.to_datetime(raw["issue_d"])
    raw["earliest_cr_line"] = pd.to_datetime(raw["earliest_cr_line"])
    raw["last_pymnt_d"] = pd.to_datetime(raw["last_pymnt_d"])
    # open book for IFRS 9 (all vintages, all terms) before any sampling
    open_book = raw[raw["loan_status"].isin(OPEN_STATUSES)].copy()
    write_parquet(open_book, cfg.paths.processed / "open_book.parquet")
    dev = build_sample(raw, cfg)
    if cfg.dev_mode:
        dev = dev.groupby("split", group_keys=False).sample(frac=cfg.dev_sample_frac, random_state=cfg.random_state)
        log.info("dev_mode: sampled %.0f%% of each split", 100 * cfg.dev_sample_frac)
    summary = summarize(dev)
    rate = summary["total"]["default_rate"]
    log.info("sample summary: %s", summary)
    if not 0.05 <= rate <= 0.30:
        log.warning("default rate %.3f outside 5-30%%: investigate", rate)
    summary["dev_mode"] = cfg.dev_mode
    write_json(summary, cfg.paths.metrics / "sample_summary.json")
    for name in ("train", "valid", "test"):
        write_parquet(dev[dev["split"] == name].reset_index(drop=True), cfg.paths.processed / f"{name}.parquet")


if __name__ == "__main__":
    main()
