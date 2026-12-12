"""Score arbitrary loan frames with the fitted PD (calibrated) and LGD models."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd

from credit_risk.config import Config
from credit_risk.features import attach_context, build_features
from credit_risk.io import read_json, read_parquet
from credit_risk.lgd import lgd_frame, predict_lgd


@dataclass
class Scorer:
    """Loaded models plus feature spec."""
    spec: dict[str, Any]
    gbm: lgb.Booster
    calibrator: Any
    lgd1: lgb.Booster
    lgd2: lgb.Booster
    macro: pd.DataFrame
    use_lgd_model: bool
    lgd_bench: dict[str, float]

    def score(self, df: pd.DataFrame) -> pd.DataFrame:
        """Return pd_raw, pd (calibrated lifetime), lgd, and the feature matrix columns needed downstream."""
        d = attach_context(df.reset_index(drop=True), self.macro)
        X, _ = build_features(d, self.spec)
        raw = 1 / (1 + np.exp(-self.gbm.predict(X, raw_score=True)))
        out = pd.DataFrame({"pd_raw": raw, "pd": self.calibrator.predict(raw)})
        lg = predict_lgd(self.lgd1, self.lgd2, lgd_frame(X, d["grade"]))
        bench = d["grade"].map(self.lgd_bench).fillna(np.mean(list(self.lgd_bench.values()))).to_numpy()
        out["lgd_model"] = lg["lgd"]
        out["lgd_benchmark"] = bench
        out["lgd"] = lg["lgd"] if self.use_lgd_model else bench
        out.attrs["X"] = X
        return out


def load_scorer(cfg: Config) -> Scorer:
    """Load every model artifact."""
    a = cfg.paths.artifacts
    lgd_m = read_json(cfg.paths.metrics / "lgd_metrics.json")
    return Scorer(
        spec=read_json(a / "feature_spec_py.json"),
        gbm=lgb.Booster(model_file=str(a / "pd_gbm.txt")),
        calibrator=joblib.load(a / "calibrator_gbm.joblib"),
        lgd1=lgb.Booster(model_file=str(a / "lgd_stage1.txt")),
        lgd2=lgb.Booster(model_file=str(a / "lgd_stage2.txt")),
        macro=read_parquet(cfg.paths.interim / "macro.parquet"),
        use_lgd_model=bool(lgd_m["model_beats_benchmark"]),
        lgd_bench=lgd_m["grade_benchmark"],
    )
