import pandas as pd
import pytest

from credit_risk.config import load_config
from credit_risk.features import (
    BANNED_EXACT,
    CATEGORICAL,
    ENGINEERED,
    PRICING_ONLY,
    RAW_NUMERIC,
    assert_no_leakage,
    build_features,
    fit_spec,
    is_banned,
)


def test_candidate_lists_have_no_banned_columns():
    names = RAW_NUMERIC + CATEGORICAL + ENGINEERED
    assert_no_leakage(names)
    assert not any(is_banned(n) for n in names)
    assert not set(names) & PRICING_ONLY


def test_wildcard_prefixes_banned():
    assert is_banned("hardship_status") and is_banned("settlement_amount")
    assert {"recoveries", "last_pymnt_d", "loan_status", "total_pymnt"} <= BANNED_EXACT
    with pytest.raises(AssertionError):
        assert_no_leakage(["dti", "hardship_flag"])
    with pytest.raises(AssertionError):
        assert_no_leakage(["int_rate"])


def test_built_features_clean(split_frames):
    cfg = load_config()
    spec = fit_spec(split_frames["train"], cfg)
    X, names = build_features(split_frames["test"], spec)
    assert list(X.columns) == names == spec["feature_names"]
    assert_no_leakage(names)
    X2, names2 = build_features(split_frames["valid"], spec)
    assert names2 == names and isinstance(X2, pd.DataFrame)
