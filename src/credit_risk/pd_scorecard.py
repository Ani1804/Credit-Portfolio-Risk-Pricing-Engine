"""Phase 5.1: WoE logistic-regression scorecard (benchmark) with a points table."""
from __future__ import annotations

import logging

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from credit_risk.config import Config, load_config, setup_logging
from credit_risk.features import load_matrices
from credit_risk.io import write_json
from credit_risk.metrics import all_metrics, auc
from credit_risk.woe import WoEBinner

log = logging.getLogger(__name__)
BASE_SCORE, PDO, BASE_ODDS = 600.0, 20.0, 50.0
DUPLICATES = {"log_annual_inc"}  # monotone transform of annual_inc: same bins, would double count


def select_features(binner: WoEBinner, X_woe: pd.DataFrame, min_iv: float = 0.02, max_corr: float = 0.85) -> list[str]:
    """Keep IV >= min_iv, drop duplicates, then drop the lower-IV member of highly correlated WoE pairs."""
    iv = binner.iv_table()
    cand = [f for f in iv.loc[iv["iv"] >= min_iv, "feature"] if f not in DUPLICATES]
    keep: list[str] = []
    corr = X_woe[cand].corr().abs()
    for f in cand:  # already sorted by IV descending
        if all(corr.loc[f, k] < max_corr for k in keep):
            keep.append(f)
    return keep


def points_table(binner: WoEBinner, features: list[str], coef: np.ndarray, intercept: float) -> pd.DataFrame:
    """Scorecard points per bin. Score = offset + factor * ln(good:bad odds)."""
    factor = PDO / np.log(2)
    offset = BASE_SCORE - factor * np.log(BASE_ODDS)
    rows = []
    for f, b in zip(features, coef, strict=True):
        fb = binner.bins[f]
        for i, w in enumerate(fb.woe):
            pts = -(b * w + intercept / len(features)) * factor + offset / len(features)
            rows.append({"feature": f, "bin": fb.labels[i], "count": fb.counts[i], "bad_rate": fb.bads[i] / max(fb.counts[i], 1),
                         "woe": w, "coef": b, "points": pts})
    return pd.DataFrame(rows)


def score_from_pd(pd_: np.ndarray) -> np.ndarray:
    """Convert PD to scorecard points (good:bad odds = (1-PD)/PD)."""
    factor = PDO / np.log(2)
    offset = BASE_SCORE - factor * np.log(BASE_ODDS)
    p = np.clip(pd_, 1e-6, 1 - 1e-6)
    return offset + factor * np.log((1 - p) / p)


def run(cfg: Config) -> dict:
    """Fit, tune C on valid AUC, write scorecard table, metrics and predictions."""
    data = load_matrices(cfg)
    X_tr, y_tr = data["train"]
    binner: WoEBinner = joblib.load(cfg.paths.artifacts / "woe_binner.joblib")
    woe = {s: binner.transform(X) for s, (X, _) in data.items()}
    feats = select_features(binner, woe["train"])
    log.info("scorecard features (%d): %s", len(feats), feats)
    best = (-1.0, 1.0)
    for c in (0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1.0, 3.0):
        m = LogisticRegression(C=c, max_iter=1000).fit(woe["train"][feats], y_tr)
        a = auc(data["valid"][1], m.predict_proba(woe["valid"][feats])[:, 1])
        if a > best[0]:
            best = (a, c)
    model = LogisticRegression(C=best[1], max_iter=2000).fit(woe["train"][feats], y_tr)
    # In WoE space (WoE = ln good/bad) coefficients on a default model should be negative.
    coef, intercept = model.coef_[0], float(model.intercept_[0])
    # logit(PD) = intercept + sum(coef*woe); score uses ln(good:bad) = -(logit PD)
    tab = points_table(binner, feats, coef, intercept)
    cfg.paths.metrics.mkdir(parents=True, exist_ok=True)
    tab.to_csv(cfg.paths.metrics / "scorecard.csv", index=False)
    preds, metrics = {}, {"features": feats, "best_C": best[1]}
    for s, (_, y) in data.items():
        p = model.predict_proba(woe[s][feats])[:, 1]
        preds[s] = p
        metrics[s] = all_metrics(y, p)
        log.info("scorecard %s AUC %.4f", s, metrics[s]["auc"])
    write_json(metrics, cfg.paths.metrics / "pd_scorecard_metrics.json")
    joblib.dump({"model": model, "features": feats, "binner": binner}, cfg.paths.artifacts / "pd_scorecard.joblib")
    for s, p in preds.items():
        pd.DataFrame({"pd_raw": p}).to_parquet(cfg.paths.artifacts / f"pd_scorecard_{s}.parquet")
    return metrics


def main() -> None:
    """Entry point."""
    setup_logging()
    run(load_config())


if __name__ == "__main__":
    main()
