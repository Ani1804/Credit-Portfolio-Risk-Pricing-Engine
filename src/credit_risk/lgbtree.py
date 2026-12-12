"""Pure-numpy evaluator for LightGBM ``dump_model`` JSON (mirrors the TypeScript engine).

Provides raw-score prediction and Saabas path attributions (used for reason codes).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

ZERO_EPS = 1e-35


@dataclass
class FlatTree:
    """A tree flattened to arrays. Leaves are encoded as negative child ids (-1 - leaf_index)."""
    feature: np.ndarray
    threshold: np.ndarray            # numeric threshold (NaN for categorical)
    is_cat: np.ndarray
    cat_sets: list[frozenset[int]]
    default_left: np.ndarray
    missing_type: np.ndarray          # 0 None, 1 Zero, 2 NaN
    left: np.ndarray
    right: np.ndarray
    value: np.ndarray                 # internal node values
    leaf_value: np.ndarray


def _flatten(tree: dict[str, Any]) -> FlatTree:
    feats, thr, cat, sets, dl, mt, lc, rc, val = [], [], [], [], [], [], [], [], []
    leaves: list[float] = []

    def walk(node: dict[str, Any]) -> int:
        if "leaf_value" in node:
            leaves.append(float(node["leaf_value"]))
            return -len(leaves)
        i = len(feats)
        feats.append(int(node["split_feature"]))
        iscat = node["decision_type"] == "=="
        cat.append(iscat)
        thr.append(np.nan if iscat else float(node["threshold"]))
        sets.append(frozenset(int(x) for x in str(node["threshold"]).split("||")) if iscat else frozenset())
        dl.append(bool(node["default_left"]))
        mt.append({"None": 0, "Zero": 1, "NaN": 2}[node["missing_type"]])
        val.append(float(node["internal_value"]))
        lc.append(0)
        rc.append(0)
        lc[i] = walk(node["left_child"])
        rc[i] = walk(node["right_child"])
        return i

    root = walk(tree)
    if root < 0:  # single-leaf tree
        return FlatTree(np.array([0]), np.array([0.0]), np.array([False]), [frozenset()], np.array([True]),
                        np.array([0]), np.array([-1]), np.array([-1]), np.array([leaves[0]]), np.array(leaves))
    return FlatTree(np.array(feats), np.array(thr), np.array(cat), sets, np.array(dl), np.array(mt),
                    np.array(lc), np.array(rc), np.array(val), np.array(leaves))


def flatten_model(dump: dict[str, Any]) -> list[FlatTree]:
    """Flatten every tree of a dump_model() dict."""
    return [_flatten(t["tree_structure"]) for t in dump["tree_info"]]


def _go_left(t: FlatTree, node: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Vectorised split decision for rows currently at internal nodes `node`."""
    f = t.feature[node]
    v = x[np.arange(len(node)), f].astype(float)
    nan = np.isnan(v)
    mt = t.missing_type[node]
    out = np.zeros(len(node), dtype=bool)
    num = ~t.is_cat[node]
    # numeric
    vv = np.where(nan & (mt != 2), 0.0, v)
    is_missing = ((mt == 2) & nan) | ((mt == 1) & (np.abs(vv) <= ZERO_EPS))
    with np.errstate(invalid="ignore"):
        le = vv <= t.threshold[node]
    out = np.where(num, np.where(is_missing, t.default_left[node], le), out)
    # categorical
    if (~num).any():
        idx = np.where(~num)[0]
        for k in idx:
            c = v[k]
            if np.isnan(c):
                if t.missing_type[node[k]] == 2:
                    out[k] = False
                    continue
                c = 0.0
            if c < 0:
                out[k] = False
            else:
                out[k] = int(c) in t.cat_sets[node[k]]
    return out


def _walk(t: FlatTree, x: np.ndarray, contrib: np.ndarray | None) -> np.ndarray:
    n = x.shape[0]
    node = np.zeros(n, dtype=int)
    active = np.ones(n, dtype=bool)
    result = np.zeros(n)
    if len(t.leaf_value) == 1 and t.left[0] == -1 and t.right[0] == -1 and len(t.feature) == 1 and t.value[0] == t.leaf_value[0]:
        return np.full(n, t.leaf_value[0])
    while active.any():
        idx = np.where(active)[0]
        nd = node[idx]
        left = _go_left(t, nd, x[idx])
        child = np.where(left, t.left[nd], t.right[nd])
        is_leaf = child < 0
        child_val = np.where(is_leaf, t.leaf_value[np.where(is_leaf, -child - 1, 0)], t.value[np.where(is_leaf, 0, child)])
        if contrib is not None:
            np.add.at(contrib, (idx, t.feature[nd]), child_val - t.value[nd])
        done = idx[is_leaf]
        result[done] = child_val[is_leaf]
        active[done] = False
        node[idx[~is_leaf]] = child[~is_leaf]
    return result


def predict_raw(trees: list[FlatTree], x: np.ndarray) -> np.ndarray:
    """Raw score: sum of leaf values over trees."""
    return sum(_walk(t, x, None) for t in trees)


def saabas(trees: list[FlatTree], x: np.ndarray, n_features: int) -> tuple[np.ndarray, np.ndarray]:
    """Saabas attributions: (n, n_features) contributions and the (n,) bias (sum of root values)."""
    contrib = np.zeros((x.shape[0], n_features))
    bias = 0.0
    for t in trees:
        bias += t.value[0]
        _walk(t, x, contrib)
    return contrib, np.full(x.shape[0], bias)


def to_matrix(X: Any, categories: dict[str, list[str]]) -> np.ndarray:
    """DataFrame -> float matrix with categoricals as integer codes (-1/NaN -> NaN)."""
    cols = []
    for c in X.columns:
        if c in categories:
            codes = X[c].cat.codes.to_numpy().astype(float)
            codes[codes < 0] = np.nan
            cols.append(codes)
        else:
            cols.append(X[c].to_numpy(dtype=float))
    return np.column_stack(cols)
