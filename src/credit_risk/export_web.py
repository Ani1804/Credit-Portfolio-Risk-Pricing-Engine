"""Phase 14: export models and precomputed views for the static web app (web/public/data/)."""
from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from lifelines import KaplanMeierFitter
from sklearn.metrics import roc_curve

from credit_risk.calibration import Isotonic, Platt
from credit_risk.capital import capital_requirement
from credit_risk.config import ROOT, Config, load_config, setup_logging
from credit_risk.ead import ead_12m, scheduled_balance
from credit_risk.explain import reason_codes
from credit_risk.features import (
    CATEGORICAL,
    CONTEXT_INPUTS,
    ENGINEERED,
    MONOTONE,
    attach_context,
    build_features,
    load_matrices,
)
from credit_risk.io import read_json, read_parquet, write_json
from credit_risk.lgbtree import flatten_model, predict_raw, saabas, to_matrix
from credit_risk.lgd import GRADES, lgd_frame
from credit_risk.pricing import break_even_apr
from credit_risk.survival import HORIZON, durations

log = logging.getLogger(__name__)
OUT = ROOT / "web" / "public" / "data"
PARITY_N = 1000
SIZE_FILE_LIMIT, SIZE_TOTAL_LIMIT = 5_000_000, 15_000_000

LABELS: dict[str, tuple[str, str, str]] = {  # name -> (label, unit, group)
    "loan_amnt": ("Loan amount", "USD", "Loan"), "emp_length": ("Employment length", "years", "Applicant"),
    "annual_inc": ("Annual income", "USD", "Applicant"), "dti": ("Debt-to-income", "%", "Applicant"),
    "delinq_2yrs": ("Delinquencies, last 2 years", "count", "Credit file"), "inq_last_6mths": ("Inquiries, last 6 months", "count", "Credit file"),
    "open_acc": ("Open accounts", "count", "Credit file"), "pub_rec": ("Public records", "count", "Credit file"),
    "revol_bal": ("Revolving balance", "USD", "Credit file"), "revol_util": ("Revolving utilisation", "%", "Credit file"),
    "total_acc": ("Total accounts", "count", "Credit file"), "mort_acc": ("Mortgage accounts", "count", "Credit file"),
    "fico_mid": ("FICO score", "points", "Credit file"), "credit_history_months": ("Credit history length", "months", "Credit file"),
    "home_ownership": ("Home ownership", "", "Applicant"), "verification_status": ("Income verification", "", "Applicant"),
    "purpose": ("Loan purpose", "", "Loan"), "addr_state": ("State", "", "Applicant"),
}
FORM_NUMERIC = ["loan_amnt", "annual_inc", "dti", "fico_mid", "emp_length", "revol_util", "revol_bal", "open_acc", "total_acc",
                "inq_last_6mths", "delinq_2yrs", "pub_rec", "mort_acc", "credit_history_months"]
FORM_CATEGORICAL = ["home_ownership", "verification_status", "purpose", "addr_state"]


def r(x: Any, nd: int = 6) -> Any:
    """Round floats for JSON (None for NaN)."""
    if x is None:
        return None
    if isinstance(x, (float, np.floating)):
        return None if np.isnan(x) else round(float(x), nd)
    return x


def sig9(x: float) -> float:
    """Round to 9 significant digits."""
    return float(f"{x:.9g}")


def trim_tree(node: dict[str, Any]) -> dict[str, Any]:
    """Keep only the fields the TypeScript evaluator needs."""
    if "leaf_value" in node:
        return {"leaf_value": sig9(node["leaf_value"])}
    return {"split_feature": node["split_feature"], "threshold": node["threshold"], "decision_type": node["decision_type"],
            "default_left": node["default_left"], "missing_type": node["missing_type"], "internal_value": sig9(node["internal_value"]),
            "left_child": trim_tree(node["left_child"]), "right_child": trim_tree(node["right_child"])}


def trim_dump(dump: dict[str, Any], objective: str) -> dict[str, Any]:
    """Trimmed dump_model with feature names, objective and trees."""
    return {"feature_names": dump["feature_names"], "objective": objective,
            "tree_info": [{"tree_structure": trim_tree(t["tree_structure"])} for t in dump["tree_info"]]}


def jclean(df: pd.DataFrame) -> list[dict[str, Any]]:
    """DataFrame to JSON-safe records (NaN to None)."""
    out = df.astype(object).where(df.notna(), None)
    return out.to_dict("records")


def web_pd12(pd_: np.ndarray, grade: pd.Series, ratio: dict[str, float]) -> np.ndarray:
    """Web approximation of the 12-month PD: lifetime PD times the empirical 12m/lifetime ratio of the grade."""
    return np.asarray(pd_) * grade.map(ratio).fillna(np.mean(list(ratio.values()))).to_numpy()


def calibrator_json(cal: Any) -> dict[str, Any]:
    """Serialise the fitted calibrator."""
    if isinstance(cal, Isotonic):
        x, y = cal.knots
        return {"method": "isotonic", "x": [sig9(v) for v in x], "y": [sig9(v) for v in y]}
    assert isinstance(cal, Platt)
    return {"method": "platt", "a": cal.a, "b": cal.b}


def apply_calibrator(c: dict[str, Any], p: np.ndarray) -> np.ndarray:
    """Reference implementation of the calibrator the browser runs."""
    if c["method"] == "isotonic":
        return np.interp(p, c["x"], c["y"])
    q = np.clip(p, 1e-6, 1 - 1e-6)
    return 1 / (1 + np.exp(-(c["a"] * np.log(q / (1 - q)) + c["b"])))


def build_spec(cfg: Config, spec: dict[str, Any], macro: pd.DataFrame, extras: dict[str, Any]) -> dict[str, Any]:
    """feature_spec.json: everything the browser needs to rebuild features and finance numbers."""
    m = macro.copy()
    m["date"] = pd.to_datetime(m["date"])
    m = m.sort_values("date")
    unr, unr12 = float(m["unrate"].iloc[-1]), float(m["unrate"].iloc[-1] - m["unrate"].iloc[-13])
    numeric_inputs = {}
    for f in FORM_NUMERIC:
        if f == "fico_mid":
            lo, hi, med = 625.0, 845.0, 695.0
        elif f == "credit_history_months":
            lo, hi, med = 24.0, 480.0, 180.0
        else:
            lo, hi = spec["ranges"].get(f, [0.0, 1.0])
            med = spec["medians"].get(f, 0.0)
        lab, unit, grp = LABELS[f]
        numeric_inputs[f] = {"label": lab, "unit": unit, "group": grp, "min": r(max(lo, 0.0)), "max": r(hi), "default": r(med)}
    return {
        "feature_names": spec["feature_names"], "numeric": spec["numeric"], "categorical": spec["categorical"],
        "categories": spec["categories"], "caps": {k: r(v, 9) for k, v in spec["caps"].items()}, "medians": {k: r(v, 9) for k, v in spec["medians"].items()},
        "modes": spec["modes"], "constants": spec["constants"], "engineered": ENGINEERED, "context_inputs": CONTEXT_INPUTS,
        "flagged": ["mths_since_last_delinq", "mths_since_last_record"], "monotone": MONOTONE,
        "form": {"numeric": [{"name": f, **numeric_inputs[f]} for f in FORM_NUMERIC],
                 "categorical": [{"name": f, "label": LABELS[f][0], "group": LABELS[f][2], "options": spec["categories"][f],
                                  "default": spec["modes"][f]} for f in FORM_CATEGORICAL],
                 "grades": GRADES},
        "pricer_context": {"unrate_at_issue": r(unr, 4), "unrate_change_12m": r(unr12, 4), "as_of": str(m["date"].iloc[-1].date())},
        "formulas": {
            "fico_mid": "(fico_range_low + fico_range_high) / 2", "log_annual_inc": "ln(max(annual_inc, 1))",
            "loan_to_income": "loan_amnt / max(annual_inc, 1)", "revol_bal_to_inc": "revol_bal / max(annual_inc, 1)",
            "installment_to_income": "annuity(loan_amnt, reference_rate, term_months) / (max(annual_inc, 1) / 12)",
            "missing_flags": "1 if mths_since_last_delinq / mths_since_last_record is missing",
            "float32": "all numeric features are rounded to float32 before the trees (Math.fround)"},
        "lgd": {"feature_names": extras["lgd_feature_names"], "use_model": extras["use_lgd_model"], "grade_benchmark": extras["lgd_bench"]},
        "calibrator": extras["calibrator"], "finance": extras["finance"], "policy": extras["policy"],
        "pd12_ratio_by_grade": extras["pd12_ratio"], "default_month_by_grade": extras["default_month"], "term_months": cfg.sample.term_months,
    }


def reference_outputs(cfg: Config, rows: pd.DataFrame, spec: dict[str, Any], gbm: lgb.Booster, dump: dict[str, Any], cal: dict[str, Any],
                      lgd1: lgb.Booster, lgd2: lgb.Booster, ex: dict[str, Any]) -> pd.DataFrame:
    """Python reference results for the parity cases using the same definitions as the browser."""
    X, names = build_features(rows, spec)
    mat = to_matrix(X, spec["categories"])
    trees = flatten_model(dump)
    raw = predict_raw(trees, mat)
    contrib, _ = saabas(trees, mat, X.shape[1])
    pd_raw = 1 / (1 + np.exp(-raw))
    pd_cal = apply_calibrator(cal, pd_raw)
    lf = lgd_frame(X.reset_index(drop=True), rows["grade"].reset_index(drop=True))
    p1 = lgd1.predict(lf)
    l2 = np.clip(lgd2.predict(lf), 0, 1)
    lgd_model = (1 - p1) + p1 * l2
    bench = rows["grade"].map(ex["lgd_bench"]).to_numpy()
    lgd = lgd_model if ex["use_lgd_model"] else bench
    n = cfg.sample.term_months
    amt, apr = rows["loan_amnt"].to_numpy(dtype=float), rows["int_rate"].to_numpy(dtype=float)
    months = rows["grade"].map(ex["default_month"]).to_numpy()
    ead = scheduled_balance(amt, apr, n, np.round(months))
    ead12 = ead_12m(amt, apr, n)
    el = pd_cal * lgd * ead
    pd12 = web_pd12(pd_cal, rows["grade"], ex["pd12_ratio"])
    k = capital_requirement(pd12, lgd, cfg.finance.basel_confidence)
    cap = k * ead12
    be = np.array([break_even_apr(a, n, e / (n / 12), c, cfg.finance.cost_of_funds, cfg.finance.operating_cost, cfg.finance.hurdle_rate)
                   for a, e, c in zip(amt, el, cap, strict=True)])
    rc = reason_codes(contrib, names)
    out = pd.DataFrame({"raw_score": raw, "pd_raw": pd_raw, "pd": pd_cal, "lgd": lgd, "ead": ead, "ead_12m": ead12, "el": el, "pd_12m": pd12,
                        "k": k, "capital": cap, "break_even_apr": be})
    out["reason_codes"] = rc
    feats = pd.DataFrame(mat, columns=names)
    out["features"] = [{c: (None if np.isnan(v) else float(v)) for c, v in zip(names, row, strict=True)} for row in feats.to_numpy()]
    return out


def km_curves(cfg: Config) -> dict[str, Any]:
    """Kaplan-Meier and Cox-predicted cumulative default by grade on the test set (months 1..36)."""
    from credit_risk.survival import covariate_frame

    data = load_matrices(cfg)
    raw = read_parquet(cfg.paths.processed / "test.parquet").reset_index(drop=True)
    bundle = joblib.load(cfg.paths.artifacts / "survival.joblib")
    pdc = pd.read_parquet(cfg.paths.artifacts / "pd_gbm_cal_test.parquet")["pd_cal"].to_numpy()
    cov, _ = covariate_frame(data["test"][0].reset_index(drop=True), pdc, bundle.medians)
    F = bundle.cum_default(cov)
    dur, ev = durations(raw["issue_d"], raw["last_pymnt_d"]), raw["default"].to_numpy(dtype=float)
    t = np.arange(1, HORIZON + 1)
    out = {}
    for g in sorted(raw["grade"].unique()):
        m = (raw["grade"] == g).to_numpy()
        km = 1 - KaplanMeierFitter().fit(dur[m], ev[m]).survival_function_at_times(t).to_numpy()
        out[g] = {"n": int(m.sum()), "km": [r(v, 5) for v in km], "predicted": [r(v, 5) for v in F[m].mean(0)]}
    return {"months": t.tolist(), "by_grade": out}


def downsample(x: np.ndarray, y: np.ndarray, n: int = 200) -> tuple[list[float], list[float]]:
    """Evenly thin a curve to about n points."""
    idx = np.unique(np.linspace(0, len(x) - 1, n).astype(int))
    return [r(v, 5) for v in x[idx]], [r(v, 5) for v in y[idx]]


def run(cfg: Config) -> None:
    """Write every exported file."""
    OUT.mkdir(parents=True, exist_ok=True)
    a, mt = cfg.paths.artifacts, cfg.paths.metrics
    spec = read_json(a / "feature_spec_py.json")
    macro = read_parquet(cfg.paths.interim / "macro.parquet")
    pdm, gbm_m, lgd_m = read_json(mt / "pd_metrics.json"), read_json(mt / "pd_gbm_metrics.json"), read_json(mt / "lgd_metrics.json")
    pr_j, el_j, cap_j = read_json(mt / "pricing.json"), read_json(mt / "expected_loss.json"), read_json(mt / "capital.json")
    st_j, mc_j, ifrs_j = read_json(mt / "stress.json"), read_json(mt / "montecarlo.json"), read_json(mt / "ifrs9.json")
    val_j, surv_j = read_json(mt / "validation.json"), read_json(mt / "survival_metrics.json")
    meta = {"_mock": bool(cfg.synthetic), "_dev_sample": bool(cfg.dev_mode), "generated_at": datetime.now(UTC).strftime("%Y-%m-%d"),
            "note": "synthetic data" if cfg.synthetic else ("development sample (dev_mode)" if cfg.dev_mode else "full data")}

    def put(name: str, obj: dict[str, Any]) -> None:
        write_json({**meta, **obj}, OUT / name, indent=None)

    # models
    gbm = lgb.Booster(model_file=str(a / "pd_gbm.txt"))
    lgd1, lgd2 = lgb.Booster(model_file=str(a / "lgd_stage1.txt")), lgb.Booster(model_file=str(a / "lgd_stage2.txt"))
    d_gbm = trim_dump(gbm.dump_model(), "binary")
    put("pd_gbm.json", d_gbm)
    put("lgd_stage1.json", trim_dump(lgd1.dump_model(), "binary"))
    put("lgd_stage2.json", trim_dump(lgd2.dump_model(), "cross_entropy"))
    cal = calibrator_json(joblib.load(a / "calibrator_gbm.joblib"))
    put("calibrator.json", cal)

    el = pd.read_parquet(a / "el_test.parquet")
    capt = pd.read_parquet(a / "capital_test.parquet")
    ratio = (capt["pd_12m"] / el["pd"]).groupby(el["grade"]).mean().to_dict()
    tr = read_parquet(cfg.paths.processed / "train.parquet")
    trd = tr[tr["default"] == 1]
    from credit_risk.expected_loss import default_month

    dm = pd.Series(default_month(trd["issue_d"], trd["last_pymnt_d"], cfg.sample.term_months), index=trd.index).groupby(trd["grade"]).mean()
    extras = {"lgd_feature_names": lgd1.feature_name(), "use_lgd_model": lgd_m["model_beats_benchmark"], "lgd_bench": lgd_m["grade_benchmark"],
              "calibrator": cal, "pd12_ratio": {k: r(v, 6) for k, v in ratio.items()}, "default_month": {k: r(v, 6) for k, v in dm.items()},
              "finance": {"cost_of_funds": cfg.finance.cost_of_funds, "operating_cost": cfg.finance.operating_cost, "hurdle_rate": cfg.finance.hurdle_rate,
                          "basel_confidence": cfg.finance.basel_confidence, "pd_floor": 0.0003, "pd_cap": 0.9999, "ead_basis": cfg.el.ead_basis},
              "policy": {"pd_cutoff": r(pr_j["pd_cutoff"], 6), "rule": "approve when the offered APR covers the break-even APR and PD is at or below the cutoff"}}
    ex_ref = {"use_lgd_model": extras["use_lgd_model"], "lgd_bench": extras["lgd_bench"], "default_month": extras["default_month"], "pd12_ratio": extras["pd12_ratio"]}
    fspec = build_spec(cfg, spec, macro, extras)
    put("feature_spec.json", fspec)

    # parity cases
    test = read_parquet(cfg.paths.processed / "test.parquet")
    test = attach_context(test, macro).sample(n=min(PARITY_N, len(test)), random_state=cfg.random_state).reset_index(drop=True)
    ref = reference_outputs(cfg, test, spec, gbm, gbm.dump_model(), cal, lgd1, lgd2, ex_ref)
    in_cols = [c for c in spec["numeric"]] + ["fico_range_low", "fico_range_high", "credit_history_months", "unrate_at_issue", "unrate_change_12m"] + CATEGORICAL + ["grade", "int_rate"]
    cases = []
    for i in range(len(test)):
        inp = {c: (None if pd.isna(test.at[i, c]) else (test.at[i, c] if isinstance(test.at[i, c], str) else float(test.at[i, c]))) for c in in_cols}
        row = ref.iloc[i]
        cases.append({"input": inp, "features": row["features"], "raw_score": float(row["raw_score"]), "pd": float(row["pd"]), "lgd": float(row["lgd"]),
                      "ead": float(row["ead"]), "ead_12m": float(row["ead_12m"]), "el": float(row["el"]), "k": float(row["k"]), "capital": float(row["capital"]),
                      "break_even_apr": float(row["break_even_apr"]), "reason_codes": row["reason_codes"]})
    put("parity_cases.json", {"cases": cases})

    # precomputed views
    gm, sm = pdm["gbm"], pdm["scorecard"]
    pr_t = pd.read_parquet(a / "pricing_test.parquet")
    st_all = [s for s in st_j["scenarios"]]
    sev = next(s for s in st_all if s["scenario"] == "severe")
    base = next(s for s in st_all if s["scenario"] == "baseline")
    uplift = pr_j["raroc_uplift"]
    put("kpis.json", {"auc": gm["test"]["auc"], "gini": gm["test"]["gini"], "ks": gm["test"]["ks"], "scorecard_auc": sm["test"]["auc"],
                      "el": el_j["portfolio_el"], "realised_loss": el_j["realised_loss"], "el_vs_realised": el_j["el_vs_realised_rel"],
                      "exposure": el_j["exposure"], "el_rate": el_j["el_rate"], "realised_rate": el_j["realised_rate"],
                      "raroc_lc": pr_j["lc_policy"]["realised_raroc"], "raroc_ours": pr_j["our_policy"]["realised_raroc"], "raroc_uplift": uplift,
                      "raroc_uplift_pp": pr_j["raroc_uplift_pp"], "share_underpriced": pr_j["share_underpriced"], "capital": cap_j["capital"], "rwa": cap_j["rwa"],
                      "stressed_el_rate": sev["el_rate"], "baseline_el_rate": base["el_rate"],
                      "var_999": mc_j["scenarios"]["baseline"]["var_0.999"], "var_999_severe": mc_j["scenarios"]["severe"]["var_0.999"],
                      "portfolio_raroc": float(pr_t["profit_year"].sum() / pr_t["capital"].sum()), "ifrs9_ecl": ifrs_j["total_ecl"],
                      "ifrs9_exposure": ifrs_j["total_exposure"], "lgd_mae": lgd_m["test"]["mae_model"], "lgd_mae_benchmark": lgd_m["test"]["mae_grade_benchmark"],
                      "test_default_rate": gm["test"]["observed"], "test_loans": gm["test"]["n"]})
    by_grade = pd.read_csv(mt / "el_by_grade.csv").merge(pd.read_csv(mt / "capital_by_grade.csv")[["grade", "capital", "rwa"]], on="grade")
    pg = pd.read_csv(mt / "pricing_by_grade.csv")
    by_grade = by_grade.merge(pg[["grade", "lc_apr", "break_even", "underpricing_bp", "share_underpriced", "portfolio_raroc"]], on="grade")
    put("portfolio.json", {"by_grade": jclean(by_grade.round(6))})
    put("frontier.json", {"frontier": [{k: r(v, 5) for k, v in p.items()} for p in pr_j["frontier"]], "pd_cutoff": pr_j["pd_cutoff"],
                          "optimal_approval_rate": pr_j["optimal_approval_rate"], "lc_policy": pr_j["lc_policy"], "our_policy": pr_j["our_policy"],
                          "pd_cutoff_policy": pr_j["pd_cutoff_policy"], "raroc_uplift": uplift, "raroc_uplift_pp": pr_j["raroc_uplift_pp"]})
    put("pricing.json", {"by_grade": jclean(pg.round(6)), "share_underpriced": pr_j["share_underpriced"], "mean_underpricing_bp": pr_j["mean_underpricing_bp"]})
    scen = pd.read_csv(mt / "stress_scenarios.csv")
    put("stress.json", {"satellite": st_j["satellite"], "scenarios": jclean(scen.round(6)), "mc": mc_j["scenarios"],
                        "mc_meta": {k: mc_j[k] for k in ("n_sims", "loans_simulated", "loans_total", "scale_factor")}, "panel": st_j["panel"]})
    put("ifrs9.json", {"cells": jclean(pd.read_csv(mt / "ifrs9_by_stage_grade.csv").round(6)), "by_stage": ifrs_j["by_stage"], "scale": ifrs_j["scale_to_full_book"],
                       "total_ecl": ifrs_j["total_ecl"], "total_exposure": ifrs_j["total_exposure"], "sicr_loans": ifrs_j["sicr_loans"]})
    # ROC / KS curves
    data = load_matrices(cfg)
    y = data["test"][1]
    pdt = pd.read_parquet(a / "pd_gbm_cal_test.parquet")["pd_cal"].to_numpy()
    sct = pd.read_parquet(a / "pd_scorecard_cal_test.parquet")["pd_cal"].to_numpy()
    curves = {}
    for name, p in (("gbm", pdt), ("scorecard", sct)):
        fpr, tpr, _ = roc_curve(y, p)
        fx, ty = downsample(fpr, tpr)
        curves[name] = {"fpr": fx, "tpr": ty, "ks_gap": [r(t - f, 5) for f, t in zip(*downsample(fpr, tpr), strict=True)]}
    imp = read_json(mt / "shap_importance.json")
    pts = pd.read_csv(mt / "scorecard.csv")
    pts["points"] = pts["points"].round(2)
    sample_idx = np.random.default_rng(cfg.random_state).choice(len(pr_t), min(2000, len(pr_t)), replace=False)
    scored = pr_t.iloc[sample_idx][["grade", "pd", "lgd", "el", "loan_amnt", "int_rate", "break_even_apr", "raroc", "default"]]
    lgd_obs = el.loc[el["default"] == 1, "lgd_observed"].to_numpy()
    lh, le = np.histogram(lgd_obs, bins=25, range=(0, 1))
    put("models.json", {
        "pd": {"scorecard": {s: sm[s] for s in ("train", "valid", "test")}, "gbm": {s: gm[s] for s in ("train", "valid", "test")},
               "methods": {"scorecard": sm["method"], "gbm": gm["method"]}, "optuna": gbm_m["optuna"], "best_iteration": gbm_m["best_iteration"],
               "monotone": gbm_m["monotone"], "calibration": {"gbm": gm["test_calibration_table"], "scorecard": sm["test_calibration_table"]},
               "roc": curves, "shap": imp, "scorecard_points": jclean(pts.head(120).round(4))},
        "lgd": {"metrics": lgd_m["test"], "n_defaulted": lgd_m["n_defaulted"], "decile": lgd_m["decile_table"], "grade_benchmark": lgd_m["grade_benchmark"],
                "hist": {"counts": lh.tolist(), "edges": [round(float(e), 4) for e in le]}, "mean_observed": lgd_m["mean_lgd_observed"], "share_with_recovery": lgd_m["share_with_recovery"], "model_beats_benchmark": lgd_m["model_beats_benchmark"]},
        "survival": {**km_curves(cfg), "c_index": surv_j["c_index_test"], "ph_violations": surv_j["ph_violations"]},
        "stability": {"psi": val_j["psi"], "backtest": val_j["auc_by_vintage"], "hosmer_lemeshow": val_j["hosmer_lemeshow"], "binomial": val_j["binomial"],
                      "sensitivity": val_j["sensitivity"]},
        "scored_sample": jclean(scored.round(5))})
    md = (cfg.paths.reports / "model_validation_report.md").read_text()
    (OUT / "methodology.md").write_text(md)
    sizes = {p.name: p.stat().st_size for p in OUT.glob("*")}
    total = sum(sizes.values())
    big = {k: v for k, v in sizes.items() if v > SIZE_FILE_LIMIT}
    log.info("exported %d files, %.2f MB total; oversized: %s", len(sizes), total / 1e6, big or "none")
    if big or total > SIZE_TOTAL_LIMIT:
        raise SystemExit(f"web data over size limit: {big} total {total}")


def main() -> None:
    """Entry point."""
    setup_logging()
    from credit_risk.export_web import run as _run

    _run(load_config())


if __name__ == "__main__":
    main()
