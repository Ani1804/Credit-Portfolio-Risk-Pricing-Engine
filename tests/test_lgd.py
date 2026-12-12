import numpy as np

from credit_risk.lgd import ead_at_default, recovery_rate


def test_ead_and_recovery_rate():
    ead = ead_at_default([10000, 5000, 3000], [4000, 5000, 1000])
    assert ead.tolist() == [6000.0, 1.0, 2000.0]  # floored at 1
    rr = recovery_rate(np.array([600.0, 0.0, 5000.0]), np.array([100.0, 0.0, 0.0]), np.array([6000.0, 1.0, 2000.0]))
    assert np.allclose(rr, [500 / 6000, 0.0, 1.0])  # clipped to [0, 1]
