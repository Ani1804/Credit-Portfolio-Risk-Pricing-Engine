"""Phase 6: two-stage LGD (P(any recovery), then LGD given recovery) vs a grade-average benchmark."""
from __future__ import annotations

import logging
from typing import Any

import lightgbm as lgb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from credit_risk import plotting as P
from credit_risk.config import Config, load_config, setup_logging
from credit_risk.features import load_matrices
from credit_risk.io import read_parquet, write_json
from credit_risk.metrics import auc

log = logging.getLogger(__name__)
GRADES = list("ABCDEFG")
S1_PARAMS = {"objective": "binary", "learning_rate": 0.03, "num_leaves": 15, "min_child_samples": 40, "feature_fraction": 0.8,
             "bagging_fraction": 0.8, "bagging_freq": 1, "lambda_l2": 5.0, "verbosity": -1, "num_threads": 4}
S2_PARAMS = {**S1_PARAMS, "objective": "cross_entropy"}


def ead_at_default(funded: pd.Series | np.ndarray, rec_prncp: pd.Series | np.ndarray) -> np.ndarray:
    """Exposure at default: funded amount minus principal repaid, floored at 1."""
    return np.maximum(np.asarray(funded, dtype=float) - np.asarray(rec_prncp, dtype=float), 1.0)


def recovery_rate(recoveries: np.ndarray, fee: np.ndarray, ead: np.ndarray) -> np.ndarray:
    """Net recovery rate clipped to [0, 1]."""
    return np.clip((np.asarray(recoveries, float) - np.asarray(fee, float)) / ead, 0.0, 1.0)


def lgd_frame(X: pd.DataFrame, grade: pd.Series) -> pd.DataFrame:
    """PD feature matrix plus grade (allowed for LGD only: LGD is not used to judge LC pricing)."""
    out = X.copy()
    out["grade"] = pd.Categorical(grade.astype(object), categories=GRADES)
    return out


def predict_lgd(m1: lgb.Booster, m2: lgb.Booster, X: pd.DataFrame) -> dict[str, np.ndarray]:
    """Combined LGD = P(no recovery) * 1 + P(recovery) * E[LGD | recovery]."""
    p_rec = m1.predict(X)
    lgd_given = np.clip(m2.predict(X), 0.0, 1.0)
    return {"p_recovery": p_rec, "lgd_given_recovery": lgd_given, "lgd": (1 - p_rec) + p_rec * lgd_given}


def run(cfg: Config) -> dict[str, Any]:
    """Fit both stages on defaulted train loans, evaluate on test, score every development loan."""
    P.style()
    data = load_matrices(cfg)
    raw = {s: read_parquet(cfg.paths.processed / f"{s}.parquet") for s in data}
    frames, tgt = {}, {}
    for s, (X, _) in data.items():
        d = raw[s]
        frames[s] = lgd_frame(X.reset_index(drop=True), d["grade"].reset_index(drop=True))
        ead = ead_at_default(d["funded_amnt"], d["total_rec_prncp"])
        rr = recovery_rate(d["recoveries"].fillna(0).to_numpy(), d["collection_recovery_fee"].fillna(0).to_numpy(), ead)
        tgt[s] = pd.DataFrame({"default": d["default"].to_numpy(), "ead": ead, "rr": rr, "lgd": 1 - rr,
                               "any_rec": (rr > 0).astype(float), "grade": d["grade"].to_numpy()})
    dfl = {s: (frames[s][tgt[s]["default"].to_numpy() == 1], tgt[s][tgt[s]["default"] == 1]) for s in data}
    all_lgd = pd.concat([t["lgd"] for _, t in dfl.values()])
    log.info("defaulted loans: %s; mean LGD %.3f; share with recovery %.3f", {s: len(v[1]) for s, v in dfl.items()},
             all_lgd.mean(), pd.concat([t["any_rec"] for _, t in dfl.values()]).mean())
    cats = ["grade"] + [c for c in frames["train"].columns if isinstance(frames["train"][c].dtype, pd.CategoricalDtype) and c != "grade"]
    Xtr, ttr = dfl["train"]
    Xva, tva = dfl["valid"]
    es = [lgb.early_stopping(50, verbose=False)]
    d1 = lgb.Dataset(Xtr, ttr["any_rec"], categorical_feature=cats)
    v1 = lgb.Dataset(Xva, tva["any_rec"], reference=d1, categorical_feature=cats)
    m1 = lgb.train({**S1_PARAMS, "seed": cfg.random_state}, d1, 1500, valid_sets=[v1], callbacks=es)
    rec_tr, rec_va = ttr["any_rec"].to_numpy() == 1, tva["any_rec"].to_numpy() == 1
    d2 = lgb.Dataset(Xtr[rec_tr], ttr["lgd"][rec_tr], categorical_feature=cats)
    v2 = lgb.Dataset(Xva[rec_va], tva["lgd"][rec_va], reference=d2, categorical_feature=cats)
    m2 = lgb.train({**S2_PARAMS, "seed": cfg.random_state}, d2, 1500, valid_sets=[v2], callbacks=es)
    m1.save_model(str(cfg.paths.artifacts / "lgd_stage1.txt"), num_iteration=m1.best_iteration)
    m2.save_model(str(cfg.paths.artifacts / "lgd_stage2.txt"), num_iteration=m2.best_iteration)
    write_json(m1.dump_model(num_iteration=m1.best_iteration), cfg.paths.artifacts / "lgd_stage1_dump.json", indent=None)
    write_json(m2.dump_model(num_iteration=m2.best_iteration), cfg.paths.artifacts / "lgd_stage2_dump.json", indent=None)

    bench = ttr.groupby("grade")["lgd"].mean()
    Xte, tte = dfl["test"]
    pred = predict_lgd(m1, m2, Xte)
    bench_pred = tte["grade"].map(bench).fillna(ttr["lgd"].mean()).to_numpy()
    y = tte["lgd"].to_numpy()
    mae_m, mae_b = float(np.mean(np.abs(pred["lgd"] - y))), float(np.mean(np.abs(bench_pred - y)))
    rmse_m, rmse_b = float(np.sqrt(np.mean((pred["lgd"] - y) ** 2))), float(np.sqrt(np.mean((bench_pred - y) ** 2)))
    dec = pd.DataFrame({"pred": pred["lgd"], "obs": y})
    dec["decile"] = pd.qcut(dec["pred"].rank(method="first"), 10, labels=False)
    dtab = dec.groupby("decile").agg(pred=("pred", "mean"), obs=("obs", "mean")).reset_index()
    metrics = {
        "n_defaulted": {s: int(len(v[1])) for s, v in dfl.items()}, "mean_lgd_observed": float(all_lgd.mean()),
        "share_with_recovery": float(pd.concat([t["any_rec"] for _, t in dfl.values()]).mean()),
        "stage1_test_auc": auc(tte["any_rec"].to_numpy(), pred["p_recovery"]) if tte["any_rec"].nunique() > 1 else None,
        "test": {"mae_model": mae_m, "mae_grade_benchmark": mae_b, "rmse_model": rmse_m, "rmse_grade_benchmark": rmse_b,
                 "mean_pred": float(pred["lgd"].mean()), "mean_obs": float(y.mean())},
        "decile_table": dtab.to_dict("records"), "grade_benchmark": bench.to_dict(),
        "best_iter": {"stage1": m1.best_iteration, "stage2": m2.best_iteration},
        "model_beats_benchmark": bool(mae_m < mae_b),
    }
    write_json(metrics, cfg.paths.metrics / "lgd_metrics.json")
    log.info("LGD test MAE model %.4f vs benchmark %.4f (mean pred %.3f, obs %.3f)", mae_m, mae_b, pred["lgd"].mean(), y.mean())
    # score every development loan (defaulted or not) for EL / pricing
    for s in data:
        sc = pd.DataFrame(predict_lgd(m1, m2, frames[s]))
        sc["lgd_benchmark"] = raw[s]["grade"].map(bench).fillna(ttr["lgd"].mean()).to_numpy()
        sc.to_parquet(cfg.paths.artifacts / f"lgd_{s}.parquet")
    fig, ax = plt.subplots(figsize=(6.2, 3.8))
    ax.hist(all_lgd, bins=40, color=P.ACCENT)
    ax.set_title("LGD is concentrated near 100% with a tail of partial recoveries")
    ax.set_xlabel("Loss given default (share of EAD)")
    ax.set_ylabel("Defaulted loans (count)")
    P.save(fig, cfg.paths.figures / "lgd_distribution.png")
    fig, ax = plt.subplots(figsize=(5, 4.4))
    ax.plot([dtab.pred.min(), dtab.pred.max()], [dtab.pred.min(), dtab.pred.max()], color=P.LIGHT)
    ax.plot(dtab["pred"], dtab["obs"], marker="o", color=P.ACCENT)
    ax.set_title("LGD: predicted vs observed by decile (test)")
    ax.set_xlabel("Mean predicted LGD")
    ax.set_ylabel("Mean observed LGD")
    P.save(fig, cfg.paths.figures / "lgd_calibration.png")
    lines = ["# LGD model", "", f"Defaulted loans: {metrics['n_defaulted']}. Mean observed LGD {metrics['mean_lgd_observed']:.1%}; "
             f"{metrics['share_with_recovery']:.1%} of defaults had any recovery.", "",
             "| | MAE | RMSE |", "|---|---|---|", f"| Two-stage model | {mae_m:.4f} | {rmse_m:.4f} |",
             f"| Grade-average benchmark | {mae_b:.4f} | {rmse_b:.4f} |", "",
             f"Test mean predicted LGD {pred['lgd'].mean():.3f} vs observed {y.mean():.3f}. "
             + ("The two-stage model beats the benchmark on MAE." if mae_m < mae_b
                else "The two-stage model does NOT beat the grade benchmark on MAE; the better of the two is used downstream."),
             "", "![dist](figures/lgd_distribution.png)", "![calib](figures/lgd_calibration.png)"]
    (cfg.paths.reports / "lgd.md").write_text("\n".join(lines) + "\n")
    return metrics


def main() -> None:
    """Entry point."""
    setup_logging()
    run(load_config())


if __name__ == "__main__":
    main()
