import numpy as np

from credit_risk.capital import asset_correlation, capital_requirement, rwa


def test_k_hard_coded_example():
    # inputs: PD = 0.02, LGD = 0.9, confidence 99.9% -> K = 0.0927783 (computed once, then pinned)
    assert np.isclose(capital_requirement(0.02, 0.9), 0.0927783, atol=1e-6)
    assert 0.09 < capital_requirement(0.02, 0.9) < 0.11


def test_correlation_limits_and_monotonicity():
    assert np.isclose(asset_correlation(0.0), 0.16)         # PD -> 0 : 16%
    assert np.isclose(asset_correlation(1.0), 0.03)         # PD -> 1 : 3%
    pds = np.array([0.005, 0.02, 0.05, 0.1, 0.2])
    assert (np.diff(asset_correlation(pds)) < 0).all()
    k = capital_requirement(pds, 0.9)
    assert (np.diff(k) > 0).all()


def test_pd_floor_and_rwa():
    assert capital_requirement(0.0, 0.9) == capital_requirement(0.0003, 0.9)
    assert np.isclose(rwa(0.1, 1000.0), 1250.0)


def test_k_scales_linearly_with_lgd():
    assert np.isclose(capital_requirement(0.05, 0.45) * 2, capital_requirement(0.05, 0.9))
