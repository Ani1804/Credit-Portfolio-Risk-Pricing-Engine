"""Weight-of-evidence binning (in-house), information value and monotone merging."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

log = logging.getLogger(__name__)
MISSING = "__missing__"
OTHER = "__other__"
SMOOTH = 0.5


def woe_iv(good: np.ndarray, bad: np.ndarray) -> tuple[np.ndarray, float]:
    """WoE per bin = ln(share of goods / share of bads) with 0.5 smoothing; and total IV."""
    g = (good + SMOOTH) / (good.sum() + SMOOTH * len(good))
    b = (bad + SMOOTH) / (bad.sum() + SMOOTH * len(bad))
    woe = np.log(g / b)
    return woe, float(((g - b) * woe).sum())


def _merge_monotone(good: np.ndarray, bad: np.ndarray, increasing: bool) -> list[list[int]]:
    """Pool adjacent bins until the bad rate is monotone in the chosen direction (PAV)."""
    groups = [[i] for i in range(len(good))]
    g, b = good.astype(float).copy(), bad.astype(float).copy()
    while len(groups) > 1:
        rate = b / np.maximum(g + b, 1)
        diff = np.diff(rate) if increasing else -np.diff(rate)
        viol = np.where(diff < 0)[0]
        if len(viol) == 0:
            break
        i = int(viol[0])
        groups[i] = groups[i] + groups.pop(i + 1)
        g[i] += g[i + 1]
        b[i] += b[i + 1]
        g, b = np.delete(g, i + 1), np.delete(b, i + 1)
    return groups


@dataclass
class FeatureBins:
    """Fitted bins for one feature."""
    name: str
    kind: str                      # "numeric" | "categorical"
    edges: list[float] = field(default_factory=list)   # numeric inner edges
    levels: dict[str, int] = field(default_factory=dict)  # categorical level -> bin
    woe: list[float] = field(default_factory=list)       # per bin (last bin = missing for numeric)
    labels: list[str] = field(default_factory=list)
    counts: list[int] = field(default_factory=list)
    bads: list[int] = field(default_factory=list)
    iv: float = 0.0
    missing_bin: int | None = None


class WoEBinner:
    """Quantile WoE binner. Fit on train only."""

    def __init__(self, n_bins: int = 10, min_share: float = 0.02, rare_share: float = 0.01) -> None:
        self.n_bins, self.min_share, self.rare_share = n_bins, min_share, rare_share
        self.bins: dict[str, FeatureBins] = {}

    # -- fitting ---------------------------------------------------------------------------------
    def _fit_numeric(self, name: str, x: pd.Series, y: np.ndarray) -> FeatureBins:
        xv = x.to_numpy(dtype=float)
        miss = np.isnan(xv)
        ok = ~miss
        qs = np.unique(np.nanquantile(xv[ok], np.linspace(0, 1, self.n_bins + 1)[1:-1])) if ok.any() else np.array([])
        idx = np.digitize(xv[ok], qs)
        nb = len(qs) + 1
        bad = np.bincount(idx, weights=y[ok], minlength=nb)
        tot = np.bincount(idx, minlength=nb).astype(float)
        good = tot - bad
        # enforce minimum bin size by merging smallest-neighbour pairs
        groups = [[i] for i in range(nb)]
        while len(groups) > 1:
            sizes = np.array([tot[g].sum() for g in groups])
            j = int(np.argmin(sizes))
            if sizes[j] >= self.min_share * ok.sum():
                break
            k = j - 1 if j == len(groups) - 1 or (j > 0 and sizes[j - 1] <= sizes[j + 1]) else j + 1
            lo, hi = sorted((j, k))
            groups[lo] = groups[lo] + groups.pop(hi)
        gg = np.array([good[g].sum() for g in groups])
        bb = np.array([bad[g].sum() for g in groups])
        if len(groups) > 1 and ok.sum() > 10:
            rho = spearmanr(np.arange(len(groups)), bb / np.maximum(gg + bb, 1))[0]
            inc = bool(rho >= 0) if not np.isnan(rho) else True
            merged = _merge_monotone(gg, bb, inc)
            groups = [[i for m in grp for i in groups[m]] for grp in merged]
            gg = np.array([good[g].sum() for g in groups])
            bb = np.array([bad[g].sum() for g in groups])
        # edges: boundary after the last original bin of each group except the final one
        edges = [float(qs[g[-1]]) for g in groups[:-1]]
        labels = []
        lo = "-inf"
        for e in edges:
            labels.append(f"[{lo}, {e:.4g})")
            lo = f"{e:.4g}"
        labels.append(f"[{lo}, inf)")
        counts = (gg + bb).astype(int).tolist()
        bads = bb.astype(int).tolist()
        missing_bin = None
        if miss.any():
            g_m, b_m = float((1 - y[miss]).sum()), float(y[miss].sum())
            gg, bb = np.append(gg, g_m), np.append(bb, b_m)
            missing_bin = len(gg) - 1
            labels.append("missing")
            counts.append(int(miss.sum()))
            bads.append(int(b_m))
        woe, iv = woe_iv(gg, bb)
        return FeatureBins(name, "numeric", edges=edges, woe=woe.tolist(), labels=labels, counts=counts,
                           bads=bads, iv=iv, missing_bin=missing_bin)

    def _fit_categorical(self, name: str, x: pd.Series, y: np.ndarray) -> FeatureBins:
        s = x.astype("object").where(x.notna(), MISSING).astype(str)
        share = s.value_counts(normalize=True)
        rare = set(share[share < self.rare_share].index) - {MISSING}
        s = s.where(~s.isin(rare), OTHER)
        levels = sorted(s.unique())
        bad = np.array([y[(s == lv).to_numpy()].sum() for lv in levels])
        tot = np.array([(s == lv).sum() for lv in levels], dtype=float)
        woe, iv = woe_iv(tot - bad, bad)
        return FeatureBins(name, "categorical", levels={lv: i for i, lv in enumerate(levels)}, woe=woe.tolist(),
                           labels=list(levels), counts=tot.astype(int).tolist(), bads=bad.astype(int).tolist(), iv=iv)

    def fit(self, X: pd.DataFrame, y: pd.Series | np.ndarray) -> WoEBinner:
        """Fit bins for every column of X (numeric or category dtype)."""
        yv = np.asarray(y, dtype=float)
        for c in X.columns:
            if isinstance(X[c].dtype, pd.CategoricalDtype) or X[c].dtype == object:
                self.bins[c] = self._fit_categorical(c, X[c], yv)
            else:
                self.bins[c] = self._fit_numeric(c, X[c], yv)
        return self

    # -- transform -------------------------------------------------------------------------------
    def bin_index(self, name: str, x: pd.Series) -> np.ndarray:
        """Bin index per row."""
        fb = self.bins[name]
        if fb.kind == "numeric":
            xv = x.to_numpy(dtype=float)
            idx = np.digitize(np.nan_to_num(xv, nan=0.0), np.array(fb.edges))
            if fb.missing_bin is not None:
                idx = np.where(np.isnan(xv), fb.missing_bin, idx)
            return idx
        s = x.astype("object").where(x.notna(), MISSING).astype(str)
        other = fb.levels.get(OTHER)
        return np.array([fb.levels.get(v, other if other is not None else -1) for v in s])

    def transform(self, X: pd.DataFrame, features: list[str] | None = None) -> pd.DataFrame:
        """Replace each feature by its WoE (unseen/other -> 0)."""
        out = {}
        for c in features or list(self.bins):
            idx = self.bin_index(c, X[c])
            w = np.append(np.array(self.bins[c].woe), 0.0)
            out[c] = w[idx]
        return pd.DataFrame(out, index=X.index)

    def iv_table(self) -> pd.DataFrame:
        """Information value per feature, sorted descending."""
        t = pd.DataFrame({"feature": list(self.bins), "iv": [b.iv for b in self.bins.values()],
                          "n_bins": [len(b.woe) for b in self.bins.values()]})
        return t.sort_values("iv", ascending=False).reset_index(drop=True)
