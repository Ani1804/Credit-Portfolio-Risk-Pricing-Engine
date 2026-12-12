"""Phase 5.5: SHAP global explanations and Saabas-path reason codes."""
from __future__ import annotations

import logging

import lightgbm as lgb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap

from credit_risk import plotting as P
from credit_risk.config import Config, load_config, setup_logging
from credit_risk.features import load_matrices
from credit_risk.io import read_json, write_json
from credit_risk.lgbtree import flatten_model, saabas, to_matrix

log = logging.getLogger(__name__)
TOP_K = 4


def reason_codes(contrib: np.ndarray, names: list[str], k: int = TOP_K) -> list[list[str]]:
    """Top-k features pushing risk up (largest positive contribution to the raw score), per row."""
    out = []
    for row in contrib:
        idx = np.argsort(-row, kind="stable")[:k]
        out.append([names[i] for i in idx if row[i] > 0])
    return out


def saabas_for(dump: dict, X: pd.DataFrame, categories: dict[str, list[str]]) -> tuple[np.ndarray, np.ndarray]:
    """Saabas contributions and bias for a DataFrame using the dumped trees."""
    trees = flatten_model(dump)
    return saabas(trees, to_matrix(X, categories), X.shape[1])


def run(cfg: Config) -> None:
    """Write SHAP figures, importance JSON and reason codes for the test set."""
    P.style()
    data = load_matrices(cfg)
    X_te, _ = data["test"]
    spec = read_json(cfg.paths.artifacts / "feature_spec_py.json")
    model = lgb.Booster(model_file=str(cfg.paths.artifacts / "pd_gbm.txt"))
    names = list(X_te.columns)
    n = min(20000, len(X_te))
    sample = X_te.sample(n=n, random_state=cfg.random_state)
    explainer = shap.TreeExplainer(model)
    sv = explainer.shap_values(sample)
    sv = sv[1] if isinstance(sv, list) else sv
    imp = pd.DataFrame({"feature": names, "mean_abs_shap": np.abs(sv).mean(0)}).sort_values("mean_abs_shap", ascending=False)
    write_json(imp.head(15).to_dict("records"), cfg.paths.metrics / "shap_importance.json")
    num = sample.copy()
    for c in spec["categorical"]:
        num[c] = num[c].cat.codes.replace(-1, np.nan)
    shap.summary_plot(sv, num, show=False, max_display=15)
    plt.title("SHAP summary: drivers of PD (2015 test sample)")
    P.save(plt.gcf(), cfg.paths.figures / "shap_beeswarm.png")
    shap.summary_plot(sv, num, plot_type="bar", show=False, max_display=15)
    plt.title("Mean absolute SHAP value, top 15 features")
    plt.xlabel("Mean |SHAP value| (log-odds)")
    P.save(plt.gcf(), cfg.paths.figures / "shap_importance.png")
    for f in [f for f in imp["feature"] if f not in spec["categorical"]][:3]:
        shap.dependence_plot(f, sv, num, show=False, interaction_index=None)
        plt.title(f"SHAP dependence: {f}")
        plt.ylabel("SHAP value (log-odds)")
        P.save(plt.gcf(), cfg.paths.figures / f"shap_dependence_{f}.png")
    dump = read_json(cfg.paths.artifacts / "pd_gbm_dump.json")
    contrib, _ = saabas_for(dump, X_te, spec["categories"])
    rc = reason_codes(contrib, names)
    out = pd.DataFrame({f"reason_{i + 1}": [r[i] if len(r) > i else None for r in rc] for i in range(TOP_K)})
    out.to_parquet(cfg.paths.artifacts / "reason_codes_test.parquet")
    log.info("SHAP + reason codes done; top features: %s", imp["feature"].head(5).tolist())


def main() -> None:
    """Entry point."""
    setup_logging()
    run(load_config())


if __name__ == "__main__":
    main()
