"""Phase 4: origination-only feature engineering, identical for every split and for the web engine."""
from __future__ import annotations

import logging
import re
from typing import Any

import numpy as np
import pandas as pd

from credit_risk.config import Config, load_config, setup_logging
from credit_risk.io import read_parquet, write_json, write_parquet
from credit_risk.woe import WoEBinner

log = logging.getLogger(__name__)

BANNED_EXACT = {
    "total_pymnt", "total_pymnt_inv", "total_rec_prncp", "total_rec_int", "total_rec_late_fee", "recoveries",
    "collection_recovery_fee", "last_pymnt_d", "last_pymnt_amnt", "next_pymnt_d", "last_credit_pull_d",
    "last_fico_range_high", "last_fico_range_low", "out_prncp", "out_prncp_inv", "pymnt_plan",
    "debt_settlement_flag", "loan_status", "funded_amnt_inv", "policy_code", "id", "member_id", "url", "desc",
    "emp_title", "title", "zip_code", "default",
}
BANNED_PREFIXES = ("hardship_", "settlement_")
# Lending Club's own pricing: kept out of the PD model so it is an independent view of risk
PRICING_ONLY = {"grade", "sub_grade", "int_rate", "installment", "funded_amnt"}

CATEGORICAL = ["home_ownership", "verification_status", "purpose", "addr_state", "initial_list_status",
               "application_type"]
RAW_NUMERIC = [
    "loan_amnt", "emp_length", "annual_inc", "dti", "delinq_2yrs", "inq_last_6mths", "mths_since_last_delinq",
    "mths_since_last_record", "open_acc", "pub_rec", "revol_bal", "revol_util", "total_acc", "mort_acc",
    "pub_rec_bankruptcies", "acc_open_past_24mths", "bc_util", "num_actv_rev_tl", "percent_bc_gt_75",
    "tot_cur_bal", "total_rev_hi_lim", "avg_cur_bal", "num_tl_90g_dpd_24m", "mo_sin_old_rev_tl_op",
    "mo_sin_rcnt_tl",
]
FLAGGED = ["mths_since_last_delinq", "mths_since_last_record"]  # missing means "never"; kept with a flag
ENGINEERED = ["credit_history_months", "fico_mid", "log_annual_inc", "loan_to_income", "revol_bal_to_inc",
              "installment_to_income", "unrate_at_issue", "unrate_change_12m",
              "mths_since_last_delinq_missing", "mths_since_last_record_missing"]
CONTEXT_INPUTS = ["credit_history_months", "unrate_at_issue", "unrate_change_12m"]  # attached before build
MONOTONE = {  # +1: higher value means higher PD, -1: lower PD
    "dti": 1, "revol_util": 1, "bc_util": 1, "inq_last_6mths": 1, "delinq_2yrs": 1, "pub_rec": 1,
    "loan_to_income": 1, "percent_bc_gt_75": 1, "acc_open_past_24mths": 1,
    "fico_mid": -1, "annual_inc": -1, "log_annual_inc": -1, "credit_history_months": -1, "mort_acc": -1,
}


def is_banned(name: str) -> bool:
    """True if a column is a banned (post-origination or identifier) field."""
    return name in BANNED_EXACT or name.startswith(BANNED_PREFIXES)


def assert_no_leakage(names: list[str]) -> None:
    """Raise if any banned or pricing-only column is among the PD feature names."""
    bad = [n for n in names if is_banned(n) or n in PRICING_ONLY]
    if bad:
        raise AssertionError(f"leakage: banned columns in feature list: {bad}")


def annuity_payment(principal: np.ndarray | float, annual_rate: float, n_months: int) -> np.ndarray | float:
    """Level monthly payment of an amortising loan (annual_rate as a fraction)."""
    r = annual_rate / 12.0
    return principal * r / (1 - (1 + r) ** (-n_months))


def attach_context(df: pd.DataFrame, macro: pd.DataFrame) -> pd.DataFrame:
    """Add credit_history_months and macro-at-issue columns (needs issue_d, earliest_cr_line)."""
    out = df.copy()
    issue = pd.to_datetime(out["issue_d"])
    early = pd.to_datetime(out["earliest_cr_line"])
    out["credit_history_months"] = ((issue.dt.year - early.dt.year) * 12 + (issue.dt.month - early.dt.month)).astype("float32")
    m = macro.copy()
    m["date"] = pd.to_datetime(m["date"]).dt.to_period("M").dt.to_timestamp()
    m = m.sort_values("date").set_index("date")
    m["unrate_change_12m"] = m["unrate"] - m["unrate"].shift(12)
    key = issue.dt.to_period("M").dt.to_timestamp()
    out["unrate_at_issue"] = key.map(m["unrate"]).astype("float32").to_numpy()
    out["unrate_change_12m"] = key.map(m["unrate_change_12m"]).astype("float32").to_numpy()
    return out


def fit_spec(train: pd.DataFrame, cfg: Config) -> dict[str, Any]:
    """Fit feature spec on TRAIN only: kept columns, caps, category maps, defaults and constants."""
    kept, dropped = [], {}
    for c in RAW_NUMERIC:
        miss = float(train[c].isna().mean())
        if miss > cfg.data.max_missing_frac and c not in FLAGGED:
            dropped[c] = miss
        else:
            kept.append(c)
    if dropped:
        log.info("dropped features (> %.0f%% missing): %s", 100 * cfg.data.max_missing_frac, dropped)
    caps = {c: float(np.nanquantile(train[c].astype(float), 0.99)) for c in kept}
    cats = {}
    for c in CATEGORICAL:
        share = train[c].value_counts(normalize=True)
        cats[c] = sorted(share[share >= 0.002].index.astype(str).tolist())
    med = {c: float(np.nanmedian(train[c].astype(float))) for c in kept}
    mode = {c: str(train[c].mode().iloc[0]) for c in CATEGORICAL}
    lo_hi = {c: [float(np.nanquantile(train[c].astype(float), 0.01)), caps[c]] for c in kept}
    spec = {
        "numeric": kept, "categorical": CATEGORICAL, "dropped": dropped, "caps": caps, "categories": cats,
        "medians": med, "modes": mode, "ranges": lo_hi,
        "constants": {"reference_rate": cfg.finance.reference_rate, "term_months": cfg.sample.term_months},
        "monotone": {k: v for k, v in MONOTONE.items()},
    }
    spec["feature_names"] = feature_names(spec)
    assert_no_leakage(spec["feature_names"])
    return spec


def feature_names(spec: dict[str, Any]) -> list[str]:
    """Ordered feature names produced by build_features for this spec."""
    names = list(spec["numeric"])
    eng = [e for e in ENGINEERED if not e.endswith("_missing") or e.removesuffix("_missing") in spec["numeric"]]
    names += eng
    names += list(spec["categorical"])
    return names


def build_features(df: pd.DataFrame, spec: dict[str, Any]) -> tuple[pd.DataFrame, list[str]]:
    """Build the PD feature matrix. df must carry the context columns from attach_context."""
    ref, n = spec["constants"]["reference_rate"], spec["constants"]["term_months"]
    out = pd.DataFrame(index=df.index)
    for c in spec["numeric"]:
        v = df[c].astype("float32")
        out[c] = v.clip(upper=np.float32(spec["caps"][c]))
    out["credit_history_months"] = df["credit_history_months"].astype("float32")
    out["fico_mid"] = ((df["fico_range_low"] + df["fico_range_high"]) / 2).astype("float32")
    inc = df["annual_inc"].astype("float64").clip(lower=1.0)
    out["log_annual_inc"] = np.log(inc).astype("float32")
    out["loan_to_income"] = (df["loan_amnt"] / inc).astype("float32")
    out["revol_bal_to_inc"] = (df["revol_bal"] / inc).astype("float32")
    pay = annuity_payment(df["loan_amnt"].astype("float64"), ref, n)
    out["installment_to_income"] = (pay / (inc / 12.0)).astype("float32")
    out["unrate_at_issue"] = df["unrate_at_issue"].astype("float32")
    out["unrate_change_12m"] = df["unrate_change_12m"].astype("float32")
    for c in FLAGGED:
        if c in spec["numeric"]:
            out[f"{c}_missing"] = df[c].isna().astype("float32")
    for c in spec["categorical"]:
        lv = spec["categories"][c]
        out[c] = pd.Categorical(df[c].astype("object").where(df[c].isin(lv), None), categories=lv)
    names = feature_names(spec)
    return out[names], names


def _snake(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def load_split(cfg: Config, name: str, macro: pd.DataFrame) -> pd.DataFrame:
    """Read a processed split and attach context columns."""
    return attach_context(read_parquet(cfg.paths.processed / f"{name}.parquet"), macro)


def main() -> None:
    """Fit spec + WoE bins on train; write feature matrices, IV table and the spec."""
    setup_logging()
    cfg = load_config()
    macro = read_parquet(cfg.paths.interim / "macro.parquet")
    splits = {s: load_split(cfg, s, macro) for s in ("train", "valid", "test")}
    spec = fit_spec(splits["train"], cfg)
    write_json(spec, cfg.paths.artifacts / "feature_spec_py.json")
    X_tr, names = build_features(splits["train"], spec)
    binner = WoEBinner().fit(X_tr, splits["train"]["default"].to_numpy())
    iv = binner.iv_table()
    iv["selected"] = iv["iv"] >= 0.02
    cfg.paths.metrics.mkdir(parents=True, exist_ok=True)
    iv.to_csv(cfg.paths.metrics / "iv_table.csv", index=False)
    import joblib
    joblib.dump(binner, cfg.paths.artifacts / "woe_binner.joblib")
    for s, d in splits.items():
        X, cols = build_features(d, spec)
        assert cols == names
        X = X.copy()
        X["default"] = d["default"].to_numpy()
        write_parquet(X, cfg.paths.processed / f"X_{s}.parquet")
    log.info("features: %d, IV>=0.02: %d", len(names), int(iv["selected"].sum()))
    log.info("top IV:\n%s", iv.head(8).to_string(index=False))


if __name__ == "__main__":
    main()


def load_matrices(cfg: Config) -> dict[str, tuple[pd.DataFrame, np.ndarray]]:
    """Read X_{split}.parquet, restore categorical dtypes from the saved spec, return (X, y) per split."""
    from credit_risk.io import read_json
    spec = read_json(cfg.paths.artifacts / "feature_spec_py.json")
    out = {}
    for s in ("train", "valid", "test"):
        d = read_parquet(cfg.paths.processed / f"X_{s}.parquet")
        y = d.pop("default").to_numpy(dtype="float32")
        for c in spec["categorical"]:
            d[c] = pd.Categorical(d[c].astype("object"), categories=spec["categories"][c])
        out[s] = (d, y)
    return out
