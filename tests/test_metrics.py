import numpy as np

from credit_risk.metrics import auc, calibration_table, gini, ks_stat, psi, psi_status


def test_auc_gini_ks_known_values():
    y = np.array([0, 0, 1, 1])
    p = np.array([0.1, 0.4, 0.35, 0.8])
    assert auc(y, p) == 0.75
    assert gini(y, p) == 0.5
    assert np.isclose(ks_stat(y, p), 0.5)


def test_psi_identity_and_shift():
    rng = np.random.default_rng(1)
    a = rng.normal(size=20000)
    assert psi(a, a) < 1e-9
    assert psi(a, rng.normal(size=20000)) < 0.02
    shifted = psi(a, rng.normal(1.0, 1.0, size=20000))
    assert shifted > 0.25 and psi_status(shifted) == "action"
    assert psi_status(0.05) == "stable" and psi_status(0.15) == "monitor"


def test_psi_hand_computed():
    # reference 50/50 across one edge; actual 70/30 -> (0.7-0.5)ln(1.4)+(0.3-0.5)ln(0.6)
    ref = np.array([0.0] * 50 + [1.0] * 50)
    act = np.array([0.0] * 70 + [1.0] * 30)
    expected = 0.2 * np.log(1.4) + (-0.2) * np.log(0.6)
    assert np.isclose(psi(ref, act, n_bins=2), expected)


def test_calibration_table_perfect():
    rng = np.random.default_rng(0)
    p = rng.uniform(0, 0.5, 50000)
    y = (rng.random(50000) < p).astype(int)
    t = calibration_table(y, p)
    assert len(t) == 10 and (abs(t.expected - t.observed) < 0.02).all()
