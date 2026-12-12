import pandas as pd

from credit_risk.clean import add_target, assign_split, build_sample, summarize
from credit_risk.config import load_config


def _loans() -> pd.DataFrame:
    years = [2007, 2010, 2013, 2014, 2015, 2016, 2012, 2015]
    status = ["Fully Paid", "Charged Off", "Fully Paid", "Default", "Fully Paid", "Fully Paid", "Current", "Late (16-30 days)"]
    return pd.DataFrame({"issue_year": years, "loan_status": status, "term_months": [36] * 6 + [36, 60]})


def test_target_mapping():
    d = add_target(_loans())
    assert d["default"].tolist()[:2] == [0, 1]
    assert d["default"].isna().sum() == 2  # Current + Late are unresolved


def test_splits_disjoint_and_ordered():
    cfg = load_config()
    d = build_sample(_loans(), cfg)
    assert set(d["split"]) <= {"train", "valid", "test"}
    assert d["issue_year"][d.split == "train"].max() < d["issue_year"][d.split == "valid"].min()
    assert d["issue_year"][d.split == "valid"].max() < d["issue_year"][d.split == "test"].min()
    assert 2016 not in set(d["issue_year"]) and 60 not in set(d["term_months"])
    assert summarize(d)["total"]["rows"] == len(d)


def test_assign_split_boundaries():
    cfg = load_config()
    s = assign_split(pd.Series([2007, 2013, 2014, 2015, 2016]), cfg)
    assert s.tolist() == ["train", "train", "valid", "test", "none"]
