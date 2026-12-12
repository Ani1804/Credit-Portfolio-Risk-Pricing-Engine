import numpy as np

from credit_risk.ead import annuity_payment, balance_path, ead_12m, scheduled_balance
from credit_risk.expected_loss import default_month, expected_loss


def test_annuity_known_example():
    # $10,000 at 10% for 36 months -> $322.67
    assert round(annuity_payment(10000.0, 0.10, 36), 2) == 322.67


def test_balance_amortises_to_zero():
    assert scheduled_balance(10000.0, 0.10, 36, 0) == 10000.0
    assert abs(scheduled_balance(10000.0, 0.10, 36, 36)) < 1e-6
    # after 12 payments the balance is about 6,975 (hand check with the annuity formula)
    assert abs(scheduled_balance(10000.0, 0.10, 36, 12) - 6975.0) < 30


def test_zero_rate_linear():
    assert np.isclose(scheduled_balance(3600.0, 0.0, 36, 12), 2400.0)


def test_ead_12m_between_bounds():
    e = ead_12m(np.array([10000.0]), np.array([0.10]), 36)[0]
    path = balance_path(np.array([10000.0]), np.array([0.10]), 36)[0]
    assert path[12] < e < path[1]


def test_expected_loss_and_default_month():
    assert np.isclose(expected_loss(0.1, 0.9, 5000.0), 450.0)
    import pandas as pd
    k = default_month(pd.Series(pd.to_datetime(["2014-01-01"])), pd.Series(pd.to_datetime(["2014-09-01"])), 36)
    assert k.tolist() == [8.0]
