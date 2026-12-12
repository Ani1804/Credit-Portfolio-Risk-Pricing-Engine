import numpy as np
import pandas as pd

from credit_risk.ifrs9 import assign_stage, ecl_core, marginal_pds


def test_staging_rules():
    status = pd.Series(["Current", "Current", "Late (16-30 days)", "Default", "In Grace Period"])
    pd_now = np.array([0.05, 0.40, 0.05, 0.05, 0.05])
    pd_orig = np.array([0.10, 0.10, 0.10, 0.10, 0.10])
    assert assign_stage(status, pd_now, pd_orig).tolist() == [1, 2, 2, 3, 2]


def test_marginal_pds_sum_to_remaining_default_probability():
    shape = np.tile(np.linspace(1 / 36, 1.0, 36), (2, 1))
    mp = marginal_pds(np.array([0.2, 0.1]), shape, np.array([0.0, 0.0]), np.array([36.0, 36.0]), 36)
    surv = np.prod(1 - mp, axis=1)
    assert np.allclose(1 - surv, [0.2, 0.1], atol=1e-6)


def test_ecl_stage_ordering_and_stage3():
    n = 3
    shape = np.tile(np.linspace(1 / 36, 1.0, 36), (n, 1))
    kw = dict(pd_life=np.full(n, 0.15), shape=shape, lgd=np.full(n, 0.9), balance=np.full(n, 5000.0), rate=np.full(n, 0.12),
              elapsed=np.full(n, 6.0), term=np.full(n, 36.0), funded=np.full(n, 8000.0))
    e = ecl_core(stage=np.array([1, 2, 3]), **kw)
    assert e[0] < e[1] < e[2]
    assert np.isclose(e[2], 0.9 * 5000.0)
