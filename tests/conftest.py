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
