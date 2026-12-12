import numpy as np
import pandas as pd

from credit_risk.woe import WoEBinner, woe_iv


def test_woe_iv_toy_example():
    # bin A: 80 good / 20 bad ; bin B: 40 good / 60 bad (smoothing of 0.5 per bin)
    woe, iv = woe_iv(np.array([80.0, 40.0]), np.array([20.0, 60.0]))
    g = np.array([80.5, 40.5]) / 121.0
    b = np.array([20.5, 60.5]) / 81.0
    assert np.allclose(woe, np.log(g / b))
    assert np.isclose(iv, ((g - b) * np.log(g / b)).sum())
    assert woe[0] > 0 > woe[1]  # the safer bin has positive WoE


def test_binner_monotone_and_missing():
    rng = np.random.default_rng(0)
    x = rng.normal(size=6000)
    y = (rng.random(6000) < 1 / (1 + np.exp(-(x - 1.5)))).astype(int)
    x_s = pd.Series(x).mask(rng.random(6000) < 0.05)
    cat = pd.Series(rng.choice(["a", "b", "c"], 6000), dtype="category")
    b = WoEBinner(n_bins=8).fit(pd.DataFrame({"x": x_s, "c": cat}), y)
    fb = b.bins["x"]
    w = np.array(fb.woe[: fb.missing_bin])
    assert (np.diff(w) <= 1e-12).all() or (np.diff(w) >= -1e-12).all()  # monotone WoE
    assert fb.missing_bin is not None and fb.iv > 0.1
    t = b.transform(pd.DataFrame({"x": x_s, "c": cat}))
    assert t.shape == (6000, 2) and not t.isna().any().any()
    assert b.iv_table().iloc[0]["feature"] == "x"
