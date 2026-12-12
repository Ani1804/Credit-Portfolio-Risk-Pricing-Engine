"""Phase 5: write reports/pd.md from the saved metrics (no hand-typed numbers)."""
from __future__ import annotations

import logging

from credit_risk.config import load_config, setup_logging
from credit_risk.io import read_json

log = logging.getLogger(__name__)


def main() -> None:
    """Comparison table of scorecard vs LightGBM, uncalibrated and calibrated."""
    setup_logging()
    cfg = load_config()
    m = read_json(cfg.paths.metrics / "pd_metrics.json")
    g = read_json(cfg.paths.metrics / "pd_gbm_metrics.json")
    lines = ["# PD models", "",
             "Out-of-time split: train 2007-2013, validation 2014, test 2015. "
             + ("Metrics below come from the dev_mode sample." if cfg.dev_mode else "Full data."), "",
             "## Discrimination and calibration", "",
             "| Model | Split | AUC | Gini | KS | Brier | Mean PD | Observed |", "|---|---|---|---|---|---|---|---|"]
    for model, label in (("scorecard", "WoE scorecard"), ("gbm", "LightGBM (monotone)")):
        for s in ("train", "valid", "test"):
            x = m[model][s]
            lines.append(f"| {label} (calibrated) | {s} | {x['auc']:.3f} | {x['gini']:.3f} | {x['ks']:.3f} | "
                         f"{x['brier']:.4f} | {x['mean_pred']:.2%} | {x['observed']:.2%} |")
    lines += ["", f"Calibration method chosen: scorecard = {m['scorecard']['method']}, LightGBM = {m['gbm']['method']} "
              f"(5-fold out-of-fold validation Brier). Test mean-PD gap: scorecard {m['scorecard']['test_mean_gap_pp']:+.2f}pp, "
              f"LightGBM {m['gbm']['test_mean_gap_pp']:+.2f}pp.", "",
              f"Optuna: {g['optuna']['n_trials']} trials, best validation AUC {g['optuna']['valid_auc']:.4f}; "
              f"final model has {g['best_iteration']} trees.", "",
              "Monotone constraints applied: " + ", ".join(f"{k} ({'+' if v > 0 else '-'})" for k, v in g["monotone"].items()) + ".", "",
              "## Figures", "", "![reliability gbm](figures/pd_reliability_gbm.png)",
              "![reliability scorecard](figures/pd_reliability_scorecard.png)", "![shap beeswarm](figures/shap_beeswarm.png)",
              "![shap importance](figures/shap_importance.png)"]
    (cfg.paths.reports / "pd.md").write_text("\n".join(lines) + "\n")
    t_g, t_s = m["gbm"]["test"]["auc"], m["scorecard"]["test"]["auc"]
    log.info("test AUC gbm %.4f vs scorecard %.4f", t_g, t_s)
    assert t_g > t_s, "LightGBM must beat the scorecard on test AUC"
    assert t_g < 0.80, "test AUC above 0.80: suspect leakage"


if __name__ == "__main__":
    main()
