"""Exported (trimmed) trees must reproduce the Python reference scores that the browser engine is tested against."""
import json
from pathlib import Path

import numpy as np
import pytest

from credit_risk.lgbtree import flatten_model, predict_raw

DATA = Path(__file__).resolve().parents[1] / "web" / "public" / "data"


@pytest.mark.skipif(not (DATA / "pd_gbm.json").exists(), reason="web data not exported yet")
def test_trimmed_dump_reproduces_reference_scores():
    dump = json.loads((DATA / "pd_gbm.json").read_text())
    cases = json.loads((DATA / "parity_cases.json").read_text())["cases"][:300]
    names = dump["feature_names"]
    X = np.array([[np.nan if c["features"][n] is None else c["features"][n] for n in names] for c in cases])
    raw = predict_raw(flatten_model(dump), X)
    assert np.abs(raw - np.array([c["raw_score"] for c in cases])).max() < 1e-6
