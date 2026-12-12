import numpy as np
from scipy.stats import norm

from credit_risk.capital import asset_correlation, capital_requirement
from credit_risk.montecarlo import conditional_pd, risk_stats, simulate


def test_conditional_pd_averages_to_pd():
    z = np.random.default_rng(0).standard_normal(200_000)
    for p, r in ((0.02, 0.1), (0.15, 0.05)):
        cp = conditional_pd(np.array([p]), np.array([r]), z)
        assert abs(cp.mean() - p) < 0.002  # integrating over Z recovers the unconditional PD
    assert conditional_pd(np.array([0.05]), np.array([0.1]), np.array([-3.0, 3.0]))[0, 0] > conditional_pd(np.array([0.05]), np.array([0.1]), np.array([3.0]))[0, 0]


def test_var_matches_basel_for_large_homogeneous_pool():
    n, p, lgd = 20000, 0.03, 1.0
    rho = np.full(n, float(asset_correlation(p)))
    rng = np.random.default_rng(1)
    z = rng.standard_normal(4000)
    u = rng.random((4000, n), dtype=np.float32)
    loss = simulate(np.full(n, p), rho, np.full(n, lgd), z, u) / n
    st = risk_stats(loss, p)
    basel_k = float(capital_requirement(p, lgd))
    assert abs(st["mean"] - p) < 0.002
    assert abs(st["unexpected_loss_999"] - basel_k) < 0.35 * basel_k  # finite sims: tail estimate is noisy
    assert st["var_0.95"] < st["var_0.99"] < st["var_0.999"]
    assert norm.cdf(0) == 0.5
