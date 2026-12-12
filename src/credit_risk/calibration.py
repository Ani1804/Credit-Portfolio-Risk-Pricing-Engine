"""Phase 5.3: isotonic vs Platt calibration chosen on cross-fitted validation Brier score."""
from __future__ import annotations

import logging
from typing import Any

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import KFold

from credit_risk import plotting as P
from credit_risk.config import Config, load_config, setup_logging
from credit_risk.features import load_matrices
from credit_risk.io import write_json
from credit_risk.metrics import all_metrics, brier, calibration_table

log = logging.getLogger(__name__)


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


class Platt:
    """Platt scaling on the logit of the raw probability: PD = sigmoid(a * logit(p) + b)."""

    def fit(self, p: np.ndarray, y: np.ndarray) -> Platt:
        m = LogisticRegression(C=1e6, max_iter=1000).fit(_logit(p).reshape(-1, 1), y)
        self.a, self.b = float(m.coef_[0, 0]), float(m.intercept_[0])
        return self

    def predict(self, p: np.ndarray) -> np.ndarray:
        return 1 / (1 + np.exp(-(self.a * _logit(p) + self.b)))


class Isotonic:
    """Isotonic regression with clipping outside the fitted range."""

    def fit(self, p: np.ndarray, y: np.ndarray) -> Isotonic:
        self.m = IsotonicRegression(out_of_bounds="clip", y_min=1e-4, y_max=1 - 1e-4).fit(p, y)
        return self

    def predict(self, p: np.ndarray) -> np.ndarray:
        return self.m.predict(p)

    @property
    def knots(self) -> tuple[list[float], list[float]]:
        return self.m.X_thresholds_.tolist(), self.m.y_thresholds_.tolist()


def choose(p: np.ndarray, y: np.ndarray, seed: int) -> tuple[str, dict[str, float]]:
    """Pick the method with the lower 5-fold out-of-fold validation Brier score."""
    scores = {}
    for name, cls in (("isotonic", Isotonic), ("platt", Platt)):
        oof = np.zeros(len(y))
        for tr, te in KFold(5, shuffle=True, random_state=seed).split(p):
            oof[te] = cls().fit(p[tr], y[tr]).predict(p[te])
        scores[name] = brier(y, oof)
    return min(scores, key=scores.get), scores


def reliability_plot(tables: dict[str, pd.DataFrame], title: str, path) -> None:
    """Reliability diagram (10 bins) for several named prediction sets."""
    fig, ax = plt.subplots(figsize=(5.2, 4.6))
    hi = max(max(t["expected"].max(), t["observed"].max()) for t in tables.values()) * 1.08
    ax.plot([0, hi], [0, hi], color=P.LIGHT, lw=1, label="Perfect calibration")
    for (name, t), col in zip(tables.items(), (P.RED, P.ACCENT, P.GREEN, P.GREY), strict=False):
        ax.plot(t["expected"], t["observed"], marker="o", ms=4, color=col, label=name)
    ax.set_xlabel("Mean predicted PD")
    ax.set_ylabel("Observed default rate")
    ax.set_title(title)
    ax.legend(fontsize=7)
    P.save(fig, path)


def run(cfg: Config) -> dict[str, Any]:
    """Calibrate the GBM and the scorecard on valid, apply to all splits, write plots and metrics."""
    P.style()
    data = load_matrices(cfg)
    out: dict[str, Any] = {}
    plots: dict[str, dict[str, pd.DataFrame]] = {}
    for model in ("gbm", "scorecard"):
        raw = {s: pd.read_parquet(cfg.paths.artifacts / f"pd_{model}_{s}.parquet")["pd_raw"].to_numpy() for s in data}
        y = {s: data[s][1] for s in data}
        method, scores = choose(raw["valid"], y["valid"], cfg.random_state)
        cal = (Isotonic if method == "isotonic" else Platt)().fit(raw["valid"], y["valid"])
        log.info("%s: chose %s (oof Brier %s)", model, method, scores)
        res: dict[str, Any] = {"method": method, "oof_brier": scores}
        plots[model] = {"Uncalibrated": calibration_table(y["test"], raw["test"])}
        for s in data:
            pc = cal.predict(raw[s])
            pd.DataFrame({"pd_raw": raw[s], "pd_cal": pc}).to_parquet(cfg.paths.artifacts / f"pd_{model}_cal_{s}.parquet")
            res[s] = all_metrics(y[s], pc)
            res[f"{s}_uncalibrated"] = all_metrics(y[s], raw[s])
            res[f"{s}_calibration_table"] = calibration_table(y[s], pc).to_dict("records")
        plots[model]["Calibrated"] = pd.DataFrame(res["test_calibration_table"])
        diff = res["test"]["mean_pred"] - res["test"]["observed"]
        res["test_mean_gap_pp"] = 100 * diff
        log.info("%s test mean PD %.4f vs observed %.4f (gap %.2fpp)", model, res["test"]["mean_pred"], res["test"]["observed"], 100 * diff)
        if isinstance(cal, Isotonic):
            res["isotonic_knots"] = dict(zip(("x", "y"), cal.knots, strict=True))
        else:
            res["platt"] = {"a": cal.a, "b": cal.b}
        joblib.dump(cal, cfg.paths.artifacts / f"calibrator_{model}.joblib")
        reliability_plot(plots[model], f"Reliability on 2015 test loans: {model} (10 bins)", cfg.paths.figures / f"pd_reliability_{model}.png")
        out[model] = res
    write_json(out, cfg.paths.metrics / "pd_metrics.json")
    return out


def main() -> None:
    """Entry point."""
    setup_logging()
    # import by package path so pickled classes resolve outside `python -m`
    from credit_risk.calibration import run as _run

    _run(load_config())


if __name__ == "__main__":
    main()
