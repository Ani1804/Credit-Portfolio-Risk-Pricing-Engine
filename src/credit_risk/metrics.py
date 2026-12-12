"""Model metrics reused across phases: AUC, Gini, KS, Brier, log loss, calibration tables, PSI."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score, roc_curve


def auc(y: np.ndarray, p: np.ndarray) -> float:
    """Area under the ROC curve."""
    return float(roc_auc_score(y, p))


def gini(y: np.ndarray, p: np.ndarray) -> float:
    """Gini = 2*AUC - 1."""
    return 2.0 * auc(y, p) - 1.0


def ks_stat(y: np.ndarray, p: np.ndarray) -> float:
    """Kolmogorov-Smirnov statistic: max gap between cumulative bad and good score distributions."""
    fpr, tpr, _ = roc_curve(y, p)
    return float(np.max(tpr - fpr))


def brier(y: np.ndarray, p: np.ndarray) -> float:
    """Brier score."""
    return float(brier_score_loss(y, np.clip(p, 0, 1)))


def logloss(y: np.ndarray, p: np.ndarray) -> float:
    """Log loss with clipped probabilities."""
    return float(log_loss(y, np.clip(p, 1e-6, 1 - 1e-6), labels=[0, 1]))


def all_metrics(y: np.ndarray, p: np.ndarray) -> dict[str, float]:
    """The standard metric bundle."""
    return {"auc": auc(y, p), "gini": gini(y, p), "ks": ks_stat(y, p), "brier": brier(y, p),
            "logloss": logloss(y, p), "mean_pred": float(np.mean(p)), "observed": float(np.mean(y)), "n": int(len(y))}


def calibration_table(y: np.ndarray, p: np.ndarray, n_bins: int = 10) -> pd.DataFrame:
    """Expected vs observed default rate by prediction decile (equal-count bins)."""
    d = pd.DataFrame({"y": y, "p": p})
    d["bin"] = pd.qcut(d["p"].rank(method="first"), n_bins, labels=False)
    t = d.groupby("bin").agg(n=("y", "size"), expected=("p", "mean"), observed=("y", "mean")).reset_index()
    return t


def psi(expected: np.ndarray, actual: np.ndarray, n_bins: int = 10, eps: float = 1e-4) -> float:
    """Population stability index using quantile bins of the reference ('expected') sample."""
    e = np.asarray(expected, dtype=float)
    a = np.asarray(actual, dtype=float)
    e, a = e[~np.isnan(e)], a[~np.isnan(a)]
    edges = np.unique(np.quantile(e, np.linspace(0, 1, n_bins + 1)[1:-1]))
    pe = np.bincount(np.digitize(e, edges), minlength=len(edges) + 1) / len(e)
    pa = np.bincount(np.digitize(a, edges), minlength=len(edges) + 1) / len(a)
    pe, pa = np.maximum(pe, eps), np.maximum(pa, eps)
    return float(np.sum((pa - pe) * np.log(pa / pe)))


def psi_status(value: float) -> str:
    """<0.1 stable, 0.1-0.25 monitor, >0.25 action."""
    return "stable" if value < 0.1 else "monitor" if value <= 0.25 else "action"
