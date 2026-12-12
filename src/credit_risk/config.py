"""Configuration loader: config.yaml -> frozen dataclasses.

Set CREDIT_RISK_SYNTHETIC=1 to run the whole pipeline on a generated dataset under ``synthetic/``.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
SYNTHETIC_ENV = "CREDIT_RISK_SYNTHETIC"


def setup_logging() -> None:
    """Configure root logging once."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def is_synthetic() -> bool:
    """True when the pipeline runs on the generated synthetic dataset."""
    return os.environ.get(SYNTHETIC_ENV, "") == "1"


@dataclass(frozen=True)
class Paths:
    raw: Path
    interim: Path
    processed: Path
    artifacts: Path
    reports: Path

    @property
    def figures(self) -> Path:
        return self.reports / "figures"

    @property
    def metrics(self) -> Path:
        return self.reports / "metrics"


@dataclass(frozen=True)
class Sample:
    term_months: int
    issue_year_min: int
    issue_year_max: int


@dataclass(frozen=True)
class Split:
    train_years: tuple[int, int]
    valid_years: tuple[int, int]
    test_years: tuple[int, int]


@dataclass(frozen=True)
class Gbm:
    optuna_trials: int
    optuna_timeout_sec: int
    early_stopping_rounds: int
    max_rounds: int


@dataclass(frozen=True)
class Finance:
    cost_of_funds: float
    operating_cost: float
    hurdle_rate: float
    tax_rate: float
    basel_confidence: float
    placeholder_capital_ratio: float
    reference_rate: float


@dataclass(frozen=True)
class Stress:
    scenarios: dict[str, float]


@dataclass(frozen=True)
class MonteCarlo:
    n_sims: int
    asset_correlation: float | None
    loan_sample: int


@dataclass(frozen=True)
class DataCfg:
    snapshot_date: str
    max_missing_frac: float


@dataclass(frozen=True)
class ElCfg:
    ead_basis: str


@dataclass(frozen=True)
class SurvivalCfg:
    train_rows: int


@dataclass(frozen=True)
class Config:
    random_state: int
    dev_mode: bool
    dev_sample_frac: float
    paths: Paths
    sample: Sample
    split: Split
    gbm: Gbm
    finance: Finance
    stress: Stress
    montecarlo: MonteCarlo
    data: DataCfg
    el: ElCfg
    survival: SurvivalCfg
    synthetic: bool


def _tuple(v: Any) -> tuple[int, int]:
    return (int(v[0]), int(v[1]))


def load_config(path: Path | None = None) -> Config:
    """Load config.yaml (applying synthetic-mode overrides when enabled)."""
    raw = yaml.safe_load((path or ROOT / "config.yaml").read_text())
    synth = is_synthetic()
    base = ROOT / "synthetic" if synth else ROOT
    p = {k: base / v for k, v in raw["paths"].items()}
    ov = raw.get("synthetic", {}) if synth else {}
    gbm = dict(raw["gbm"])
    mc = dict(raw["montecarlo"])
    surv = dict(raw["survival"])
    if synth:
        gbm["optuna_trials"] = ov["gbm_trials"]
        gbm["optuna_timeout_sec"] = 300
        mc["n_sims"] = ov["n_sims"]
        mc["loan_sample"] = ov["loan_sample"]
        surv["train_rows"] = ov["survival_rows"]
    return Config(
        random_state=int(raw["random_state"]),
        dev_mode=bool(raw["dev_mode"]) and not synth,
        dev_sample_frac=float(raw["dev_sample_frac"]),
        paths=Paths(**p),
        sample=Sample(**raw["sample"]),
        split=Split(
            _tuple(raw["split"]["train_years"]),
            _tuple(raw["split"]["valid_years"]),
            _tuple(raw["split"]["test_years"]),
        ),
        gbm=Gbm(**gbm),
        finance=Finance(**raw["finance"]),
        stress=Stress(scenarios=dict(raw["stress"]["scenarios"])),
        montecarlo=MonteCarlo(**mc),
        data=DataCfg(raw["data"]["snapshot_date"], float(raw["data"]["max_missing_frac"])),
        el=ElCfg(**raw["el"]),
        survival=SurvivalCfg(**surv),
        synthetic=synth,
    )
