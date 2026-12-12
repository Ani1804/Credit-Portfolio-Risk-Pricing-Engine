import lightgbm as lgb
import numpy as np
import pandas as pd

from credit_risk.lgbtree import flatten_model, predict_raw, saabas, to_matrix


def _data():
    rng = np.random.default_rng(3)
    n = 4000
    X = pd.DataFrame({"a": rng.normal(size=n), "b": rng.integers(0, 50, n).astype(float),
                      "c": pd.Categorical(rng.choice(["x", "y", "z", "w"], n))})
    X.loc[rng.random(n) < 0.1, "a"] = np.nan
    X.loc[rng.random(n) < 0.05, "c"] = np.nan
    logit = 0.8 * X["a"].fillna(0.5) - 0.02 * X["b"] + (X["c"] == "y").astype(float)
    y = (rng.random(n) < 1 / (1 + np.exp(-logit))).astype(int)
    return X, y


def test_python_tree_engine_matches_lightgbm():
    X, y = _data()
    params = {"objective": "binary", "num_leaves": 15, "learning_rate": 0.1, "verbose": -1, "seed": 1,
              "monotone_constraints": [1, 0, 0], "min_data_in_leaf": 30}
    booster = lgb.train(params, lgb.Dataset(X, y), num_boost_round=40)
    trees = flatten_model(booster.dump_model())
    cats = {"c": list(X["c"].cat.categories)}
    m = to_matrix(X, cats)
    raw = predict_raw(trees, m)
    assert np.abs(raw - booster.predict(X, raw_score=True)).max() < 1e-9
    contrib, bias = saabas(trees, m, X.shape[1])
    assert np.abs(contrib.sum(1) + bias - raw).max() < 1e-9  # Saabas is additive
