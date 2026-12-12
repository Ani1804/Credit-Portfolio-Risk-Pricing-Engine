"""After the final full-data run no exported web file may be flagged as a sample or mock."""
import json
from pathlib import Path

import pytest

from credit_risk.config import load_config

DATA = Path(__file__).resolve().parents[1] / "web" / "public" / "data"


@pytest.mark.skipif(load_config().dev_mode or not DATA.exists(), reason="only checked for full-data runs")
def test_no_sample_or_mock_flags_in_web_data():
    flagged = []
    for f in DATA.glob("*.json"):
        head = json.loads(f.read_text())
        if isinstance(head, dict) and (head.get("_mock") or head.get("_dev_sample")):
            flagged.append(f.name)
    assert not flagged, f"sample or mock data still exported: {flagged}"
