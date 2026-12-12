"""Synthetic Lending Club-style raw data (same column names and string formats as the real file).

Used to build and test the pipeline before the real data is available. Not a model of reality:
default risk is driven by a simple latent score so every stage has signal to learn.
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from credit_risk.config import load_config, setup_logging

log = logging.getLogger(__name__)

GRADES = list("ABCDEFG")
PURPOSES = ["debt_consolidation", "credit_card", "home_improvement", "small_business", "other",
            "major_purchase", "medical", "car"]
STATES = ["CA", "NY", "TX", "FL", "IL", "NJ", "PA", "OH", "GA", "VA", "NC", "MI", "MA", "WA", "AZ", "CO"]
UNRATE = {2006: 4.6, 2007: 4.6, 2008: 5.8, 2009: 9.3, 2010: 9.6, 2011: 8.9, 2012: 8.1, 2013: 7.4,
          2014: 6.2, 2015: 5.3, 2016: 4.9, 2017: 4.4, 2018: 3.9}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _fmt_date(year: np.ndarray, month: np.ndarray) -> np.ndarray:
    return np.array([f"{MONTHS[int(m) - 1]}-{int(y)}" for y, m in zip(year, month, strict=True)], dtype=object)


def _annuity(p: np.ndarray, r_annual: np.ndarray, n: np.ndarray) -> np.ndarray:
    r = r_annual / 12.0
    return p * r / (1 - (1 + r) ** (-n))


def _balance(p: np.ndarray, r_annual: np.ndarray, n: np.ndarray, k: np.ndarray) -> np.ndarray:
    r = r_annual / 12.0
    pmt = _annuity(p, r_annual, n)
    return p * (1 + r) ** k - pmt * ((1 + r) ** k - 1) / r


def make_raw_frame(n: int = 30000, seed: int = 42, snapshot: str = "2018-12") -> pd.DataFrame:
    """Return a raw-format frame (all strings/numbers as the CSV would hold them)."""
    rng = np.random.default_rng(seed)
    snap_y, snap_m = (int(x) for x in snapshot.split("-"))
    years = rng.choice(np.arange(2007, 2019), size=n,
                       p=np.array([2, 4, 6, 10, 16, 28, 45, 70, 100, 100, 90, 60], float) / 531)
    months = rng.integers(1, 13, n)
    term = np.where(rng.random(n) < np.where(years <= 2012, 0.85, 0.7), 36, 60)
    fico = np.clip(rng.normal(695, 30, n), 610, 845).round(-0).astype(int)
    fico_low = (fico // 5) * 5
    dti = np.clip(rng.gamma(4.0, 4.5, n), 0, 60)
    inc = np.exp(rng.normal(11.1, 0.55, n)).round(0)
    amt = np.clip(rng.gamma(4.5, 3000, n), 1000, 40000).round(-2)
    util = np.clip(rng.normal(52, 25, n), 0, 120)
    inq = rng.poisson(0.8, n)
    delinq = rng.poisson(0.3, n)
    pubrec = rng.poisson(0.15, n)
    purpose = rng.choice(PURPOSES, n, p=[.5, .2, .08, .04, .08, .04, .03, .03])
    unr = np.array([UNRATE[y] for y in years])
    hist = np.clip(rng.normal(190, 80, n), 24, 600)
    z = (-2.75 + 0.032 * (dti - 18) + 0.012 * (util - 52) - 0.017 * (fico - 695)
         - 0.45 * (np.log(inc) - 11.1) + 0.10 * inq + 0.12 * delinq + 0.18 * pubrec
         + 0.0012 * (amt - 14000) / 1000 * 10 + 0.12 * (unr - 6) + 0.35 * (purpose == "small_business")
         - 0.001 * (hist - 190) + 0.45 * (term == 60) + rng.normal(0, 0.35, n))
    pd_true = 1 / (1 + np.exp(-z))
    # Lending Club style grade: noisy view of risk
    gscore = z + rng.normal(0, 0.45, n)
    cuts = np.quantile(gscore, [0.2, 0.5, 0.74, 0.88, 0.95, 0.985])
    gi = np.searchsorted(cuts, gscore)
    grade = np.array(GRADES)[gi]
    sub = np.array([f"{g}{rng.integers(1, 6)}" for g in grade])
    base_rate = np.array([0.075, 0.108, 0.137, 0.165, 0.20, 0.24, 0.27])[gi]
    int_rate = np.clip(base_rate + rng.normal(0, 0.012, n) + 0.002 * (term == 60), 0.055, 0.31)
    inst = _annuity(amt, int_rate, term.astype(float))
    # outcomes
    default_draw = rng.random(n) < np.clip(pd_true, 0, 0.95)
    issue_idx = years * 12 + (months - 1)
    snap_idx = snap_y * 12 + (snap_m - 1)
    age = snap_idx - issue_idx
    matured = age >= term
    status = np.empty(n, dtype=object)
    default_month = np.minimum(np.maximum(3, rng.gamma(4.0, 3.5, n).astype(int)), term - 1)
    for i in range(n):
        if matured[i]:
            status[i] = "Charged Off" if default_draw[i] else "Fully Paid"
        elif default_draw[i] and default_month[i] <= age[i]:
            status[i] = "Charged Off"
        else:
            u = rng.random()
            status[i] = ("Current" if u < 0.9 else "In Grace Period" if u < 0.93
                         else "Late (16-30 days)" if u < 0.955 else "Late (31-120 days)" if u < 0.985
                         else "Default" if u < 0.992 else "Fully Paid")
    old_policy = (years <= 2010) & (rng.random(n) < 0.05)
    status = np.where(old_policy & (status == "Fully Paid"), "Does not meet the credit policy. Status:Fully Paid", status)
    status = np.where(old_policy & (status == "Charged Off"), "Does not meet the credit policy. Status:Charged Off", status)
    is_def = np.isin(status, ["Charged Off", "Default", "Does not meet the credit policy. Status:Charged Off"])
    is_paid = np.isin(status, ["Fully Paid", "Does not meet the credit policy. Status:Fully Paid"])
    is_open = ~is_def & ~is_paid
    tf = term.astype(float)
    k_def = np.where(is_def, np.minimum(default_month, age).clip(1), 0).astype(float)
    k_paid = np.where(is_paid, np.minimum(np.minimum(rng.integers(10, 37, n), tf), age.clip(1)), 0).astype(float)
    bal_def = _balance(amt, int_rate, tf, k_def)
    prncp_def = np.maximum(amt - bal_def * (1 - rng.uniform(0.0, 0.08, n)), 0)
    rec_rate = np.where(rng.random(n) < 0.45, rng.uniform(0.02, 0.5, n), 0.0)
    recoveries = np.where(is_def, (amt - prncp_def) * rec_rate, 0).round(2)
    crf = (recoveries * 0.15).round(2)
    last_idx = issue_idx + np.where(is_def, k_def, np.where(is_paid, k_paid, np.minimum(age, tf)))
    last_idx = np.minimum(last_idx, snap_idx)
    pm = np.where(is_def, k_def, np.where(is_paid, k_paid, np.minimum(age, tf)))
    int_paid = np.maximum(inst * pm - np.where(is_paid, amt, np.where(is_def, prncp_def, 0)), 0)
    out_prncp = np.where(is_open, _balance(amt, int_rate, tf, np.minimum(age, tf)), 0).clip(0)
    rec_prncp = np.where(is_paid, amt, np.where(is_def, prncp_def, amt - out_prncp))
    int_paid = np.where(is_open, inst * np.minimum(age, tf) - (amt - out_prncp), int_paid)
    total_pymnt = rec_prncp + int_paid + recoveries
    last_y, last_m = last_idx // 12, last_idx % 12 + 1

    def pct(x: np.ndarray, dec: int = 2) -> np.ndarray:
        return np.array([f"{v:.{dec}f}%" for v in x], dtype=object)

    def miss(a: np.ndarray, frac: float) -> np.ndarray:
        a = a.astype(object)
        a[rng.random(n) < frac] = None
        return a

    since_delinq = np.where(delinq > 0, rng.integers(1, 80, n).astype(float), np.nan)
    since_rec = np.where(pubrec > 0, rng.integers(1, 100, n).astype(float), np.nan)
    modern = years >= 2012
    early_y = np.clip(years - (hist // 12).astype(int), 1960, 2017)
    df = pd.DataFrame({
        "id": np.arange(10_000_000, 10_000_000 + n).astype(str),
        "member_id": np.full(n, np.nan),
        "loan_amnt": amt, "funded_amnt": amt, "funded_amnt_inv": amt,
        "term": np.array([f" {t} months" for t in term], dtype=object),
        "int_rate": pct(int_rate * 100), "installment": inst.round(2),
        "grade": grade, "sub_grade": sub,
        "emp_title": np.full(n, "Manager", dtype=object),
        "emp_length": miss(rng.choice(["< 1 year", "1 year", "2 years", "3 years", "5 years", "10+ years"], n), 0.06),
        "home_ownership": rng.choice(["RENT", "MORTGAGE", "OWN"], n, p=[.45, .42, .13]),
        "annual_inc": inc,
        "verification_status": rng.choice(["Verified", "Source Verified", "Not Verified"], n),
        "issue_d": _fmt_date(years, months), "loan_status": status,
        "pymnt_plan": "n", "url": "https://example.invalid/loan", "desc": np.full(n, None, dtype=object),
        "purpose": purpose, "title": purpose, "zip_code": "123xx",
        "addr_state": rng.choice(STATES, n), "dti": dti.round(2),
        "delinq_2yrs": delinq, "earliest_cr_line": _fmt_date(early_y, rng.integers(1, 13, n)),
        "fico_range_low": fico_low, "fico_range_high": fico_low + 4, "inq_last_6mths": inq,
        "mths_since_last_delinq": since_delinq, "mths_since_last_record": since_rec,
        "open_acc": rng.poisson(11, n), "pub_rec": pubrec,
        "revol_bal": (util / 100 * rng.gamma(3, 6000, n) / 3).round(0),
        "revol_util": pct(util, 1), "total_acc": rng.poisson(25, n) + 3,
        "initial_list_status": rng.choice(["w", "f"], n),
        "out_prncp": out_prncp.round(2), "out_prncp_inv": out_prncp.round(2),
        "total_pymnt": total_pymnt.round(2), "total_pymnt_inv": total_pymnt.round(2),
        "total_rec_prncp": rec_prncp.round(2), "total_rec_int": int_paid.round(2),
        "total_rec_late_fee": 0.0, "recoveries": recoveries, "collection_recovery_fee": crf,
        "last_pymnt_d": _fmt_date(last_y, last_m), "last_pymnt_amnt": inst.round(2),
        "next_pymnt_d": np.full(n, None, dtype=object), "last_credit_pull_d": _fmt_date(last_y, last_m),
        "last_fico_range_high": fico_low + 4, "last_fico_range_low": fico_low,
        "policy_code": 1, "application_type": "Individual",
        "debt_settlement_flag": "N",
    })
    # post-2012 only columns (missing for older loans, like the real file)
    mort = rng.poisson(1.4, n).astype(float)
    bc_util = np.clip(util + rng.normal(0, 15, n), 0, 130)
    extras = {
        "mort_acc": mort, "pub_rec_bankruptcies": np.minimum(pubrec, 1).astype(float),
        "acc_open_past_24mths": rng.poisson(4, n).astype(float), "bc_util": bc_util.round(1),
        "num_actv_rev_tl": rng.poisson(5.5, n).astype(float),
        "percent_bc_gt_75": np.clip(bc_util + rng.normal(-5, 25, n), 0, 100).round(1),
        "tot_cur_bal": (rng.gamma(2, 60000, n)).round(0),
        "total_rev_hi_lim": (rng.gamma(3, 12000, n)).round(0),
        "num_tl_90g_dpd_24m": rng.poisson(0.1, n).astype(float),
        "mo_sin_old_rev_tl_op": np.clip(hist * rng.uniform(0.6, 1.0, n), 3, 600).round(0),
        "mo_sin_rcnt_tl": rng.integers(0, 40, n).astype(float),
    }
    for k, v in extras.items():
        v = v.astype(float)
        v[~modern] = np.nan
        df[k] = v
    df["avg_cur_bal"] = (df["tot_cur_bal"] / df["open_acc"].clip(lower=1)).round(0)
    # real-file quirks: some numeric columns as plain floats, footer rows
    flt = rng.random(n) < 0.0
    df.loc[flt, "int_rate"] = (int_rate[flt] * 100).round(2).astype(str)
    footer = pd.DataFrame({"id": ["Total amount funded in policy code 1: 1234", "Total amount funded in policy code 2: 12"]})
    return pd.concat([df, footer], ignore_index=True)


def main() -> None:
    """Write the synthetic raw CSV (gzipped, in a nested folder like the real download)."""
    setup_logging()
    cfg = load_config()
    n = 30000
    df = make_raw_frame(n)
    out = cfg.paths.raw / "lending-club" / "accepted_2007_to_2018Q4.csv.gz"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    log.info("wrote synthetic raw data %s (%d rows)", out, len(df))


if __name__ == "__main__":
    main()
