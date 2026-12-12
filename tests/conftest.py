"""Shared fixtures: a small synthetic raw CSV with real-file formats."""
from __future__ import annotations

from pathlib import Path

import pytest

from credit_risk.synth import make_raw_frame


@pytest.fixture(scope="session")
def raw_csv(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Gzipped raw file in a nested folder, as the real download looks."""
    d = tmp_path_factory.mktemp("raw") / "nested"
    d.mkdir()
    path = d / "accepted_2007_to_2018Q4.csv.gz"
    make_raw_frame(4000, seed=7).to_csv(path, index=False)
    return path


@pytest.fixture(scope="session")
def split_frames(raw_csv: Path, tmp_path_factory: pytest.TempPathFactory) -> dict:
    """Train/valid/test frames (with context columns) built from the small synthetic file."""
    import pandas as pd

    from credit_risk.clean import build_sample
    from credit_risk.config import load_config
    from credit_risk.features import attach_context
    from credit_risk.ingest import build_macro_fallback, ingest_loans

    out = tmp_path_factory.mktemp("interim") / "loans.parquet"
    ingest_loans(raw_csv, out)
    df = pd.read_parquet(out)
    for c in ("issue_d", "earliest_cr_line", "last_pymnt_d"):
        df[c] = pd.to_datetime(df[c])
    cfg = load_config()
    d = attach_context(build_sample(df, cfg), build_macro_fallback())
    return {s: d[d["split"] == s].reset_index(drop=True) for s in ("train", "valid", "test")}
