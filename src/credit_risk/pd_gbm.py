"""Phase 5.2: LightGBM PD challenger with monotone constraints and an Optuna search."""
from __future__ import annotations

import logging
from typing import Any

import lightgbm as lgb
import numpy as np
import optuna
import pandas as pd

from credit_risk.config import Config, load_config, setup_logging
from credit_risk.features import MONOTONE, assert_no_leakage, load_matrices
from credit_risk.io import write_json
from credit_risk.metrics import all_metrics

log = logging.getLogger(__name__)


def monotone_vector(names: list[str]) -> list[int]:
    """Monotone constraints in feature order (0 = unconstrained)."""
    return [MONOTONE.get(n, 0) for n in names]


def base_params(cfg: Config, names: list[str]) -> dict[str, Any]:
    """Fixed LightGBM parameters."""
    return {"objective": "binary", "metric": "auc", "verbosity": -1, "seed": cfg.random_state,
            "bagging_seed": cfg.random_state, "feature_fraction_seed": cfg.random_state,
            "monotone_constraints": monotone_vector(names), "monotone_constraints_method": "basic",
            "num_threads": 4, "cat_smooth": 20, "min_data_per_group": 100, "max_cat_threshold": 16}


def _fit(params: dict[str, Any], dtrain: lgb.Dataset, dvalid: lgb.Dataset, cfg: Config, rounds: int | None = None) -> lgb.Booster:
    return lgb.train(params, dtrain, num_boost_round=rounds or cfg.gbm.max_rounds, valid_sets=[dvalid],
                     callbacks=[lgb.early_stopping(cfg.gbm.early_stopping_rounds, verbose=False)])


def tune(cfg: Config, dtrain: lgb.Dataset, dvalid: lgb.Dataset, names: list[str]) -> dict[str, Any]:
    """Optuna TPE on valid AUC; returns the best sampled parameters (best trial so far on timeout)."""
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    fixed = base_params(cfg, names)

    def objective(trial: optuna.Trial) -> float:
        p = dict(fixed)
        p.update({
            "num_leaves": trial.suggest_int("num_leaves", 8, 40),
            "learning_rate": trial.suggest_float("learning_rate", 0.03, 0.15, log=True),
            "min_child_samples": trial.suggest_int("min_child_samples", 50, 600),
            "feature_fraction": trial.suggest_float("feature_fraction", 0.5, 1.0),
            "bagging_fraction": trial.suggest_float("bagging_fraction", 0.5, 1.0),
            "bagging_freq": 1,
            "lambda_l1": trial.suggest_float("lambda_l1", 1e-3, 10.0, log=True),
            "lambda_l2": trial.suggest_float("lambda_l2", 1e-3, 10.0, log=True),
            "max_depth": trial.suggest_int("max_depth", 3, 10),
        })
        m = _fit(p, dtrain, dvalid, cfg)
        trial.set_user_attr("best_iter", m.best_iteration)
        return float(m.best_score["valid_0"]["auc"])

    study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=cfg.random_state))
    study.optimize(objective, n_trials=cfg.gbm.optuna_trials, timeout=cfg.gbm.optuna_timeout_sec)
    log.info("optuna: %d trials, best valid AUC %.4f", len(study.trials), study.best_value)
    return {"params": study.best_params, "valid_auc": study.best_value, "n_trials": len(study.trials)}


def run(cfg: Config) -> dict[str, Any]:
    """Tune, retrain on train with early stopping on valid, save model, params and predictions."""
    data = load_matrices(cfg)
    X_tr, y_tr = data["train"]
    X_va, y_va = data["valid"]
    names = list(X_tr.columns)
    assert_no_leakage(names)
    cats = [c for c in names if isinstance(X_tr[c].dtype, pd.CategoricalDtype)]
    ds_params = {"feature_pre_filter": False}  # min_child_samples changes between Optuna trials
    dtrain = lgb.Dataset(X_tr, y_tr, categorical_feature=cats, free_raw_data=False, params=ds_params)
    dvalid = lgb.Dataset(X_va, y_va, reference=dtrain, categorical_feature=cats, free_raw_data=False, params=ds_params)
    res = tune(cfg, dtrain, dvalid, names)
    params = {**base_params(cfg, names), **res["params"], "bagging_freq": 1}
    model = _fit(params, dtrain, dvalid, cfg)
    log.info("final model: %d trees, valid AUC %.4f", model.best_iteration, model.best_score["valid_0"]["auc"])
    cfg.paths.artifacts.mkdir(parents=True, exist_ok=True)
    model.save_model(str(cfg.paths.artifacts / "pd_gbm.txt"), num_iteration=model.best_iteration)
    metrics: dict[str, Any] = {"best_iteration": model.best_iteration, "optuna": res,
                               "monotone": {n: MONOTONE.get(n, 0) for n in names if MONOTONE.get(n, 0)}}
    for s, (X, y) in data.items():
        raw = model.predict(X, num_iteration=model.best_iteration, raw_score=True)
        p = 1 / (1 + np.exp(-raw))
        pd.DataFrame({"raw_score": raw, "pd_raw": p}).to_parquet(cfg.paths.artifacts / f"pd_gbm_{s}.parquet")
        metrics[s] = all_metrics(y, p)
        log.info("GBM %s AUC %.4f", s, metrics[s]["auc"])
    if metrics["test"]["auc"] > 0.80:
        log.error("test AUC above 0.80: suspect leakage")
    write_json({**metrics, "params": params, "features": names}, cfg.paths.metrics / "pd_gbm_metrics.json")
    write_json(model.dump_model(num_iteration=model.best_iteration), cfg.paths.artifacts / "pd_gbm_dump.json", indent=None)
    return metrics


def main() -> None:
    """Entry point."""
    setup_logging()
    run(load_config())


if __name__ == "__main__":
    main()
