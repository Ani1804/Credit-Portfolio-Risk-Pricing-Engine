"""Phase 3: exploratory analysis as a script. Writes reports/figures/eda_*.png and reports/eda.md."""
from __future__ import annotations

import logging

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from credit_risk import plotting as P
from credit_risk.config import load_config, setup_logging
from credit_risk.features import RAW_NUMERIC, attach_context
from credit_risk.io import read_parquet

log = logging.getLogger(__name__)


def _bar(df: pd.Series, title: str, xlabel: str, path, horizontal: bool = False) -> None:
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    if horizontal:
        ax.barh(df.index.astype(str), df.values * 100, color=P.ACCENT)
        ax.set_xlabel("Default rate (%)")
        ax.set_ylabel(xlabel)
        ax.invert_yaxis()
    else:
        ax.bar(df.index.astype(str), df.values * 100, color=P.ACCENT)
        ax.set_ylabel("Default rate (%)")
        ax.set_xlabel(xlabel)
    ax.set_title(title)
    P.save(fig, path)


def main() -> None:
    """Generate EDA figures and findings from the training sample (+ all resolved vintages)."""
    setup_logging()
    P.style()
    cfg = load_config()
    fig_dir = cfg.paths.figures
    macro = read_parquet(cfg.paths.interim / "macro.parquet")
    parts = [read_parquet(cfg.paths.processed / f"{s}.parquet") for s in ("train", "valid", "test")]
    d = attach_context(pd.concat(parts, ignore_index=True), macro)
    d["fico_mid"] = (d["fico_range_low"] + d["fico_range_high"]) / 2
    notes: list[str] = []

    vint = d.groupby("issue_year")["default"].agg(["mean", "size"])
    _bar(vint["mean"], "Default rate by issue year (36-month loans)", "Issue year", fig_dir / "eda_default_by_vintage.png")
    notes.append(f"Default rate peaks at {vint['mean'].max():.1%} for the {int(vint['mean'].idxmax())} vintage "
                 f"and is lowest at {vint['mean'].min():.1%} ({int(vint['mean'].idxmin())}).")

    grade = d.groupby("grade")["default"].mean()
    _bar(grade, "Default rate rises steadily from grade A to G", "Lending Club grade", fig_dir / "eda_default_by_grade.png")
    notes.append(f"Grade A defaults {grade.iloc[0]:.1%} against {grade.iloc[-1]:.1%} for grade {grade.index[-1]}, "
                 f"a {grade.iloc[-1] / grade.iloc[0]:.1f}x spread.")

    d["fico_band"] = pd.cut(d["fico_mid"], [0, 660, 680, 700, 720, 740, 760, 900]).astype(str)
    fico = d.groupby("fico_band", observed=True)["default"].mean()
    fico = fico.reindex(sorted(fico.index, key=lambda s: float(s.split(",")[0].strip("(")))).dropna()
    _bar(fico, "Default rate falls as FICO rises", "FICO band (midpoint)", fig_dir / "eda_default_by_fico.png")
    notes.append(f"The lowest FICO band defaults {fico.iloc[0]:.1%} versus {fico.iloc[-1]:.1%} for the highest.")

    d["dti_band"] = pd.cut(d["dti"].clip(upper=40), [-1, 10, 15, 20, 25, 30, 41]).astype(str)
    dti = d.groupby("dti_band", observed=True)["default"].mean()
    dti = dti.reindex(sorted(dti.index, key=lambda s: float(s.split(",")[0].strip("(")))).dropna()
    _bar(dti, "Default rate climbs with debt-to-income", "DTI band (%)", fig_dir / "eda_default_by_dti.png")

    purpose = d.groupby("purpose")["default"].mean().sort_values(ascending=False)
    _bar(purpose.head(15), "Default rate by loan purpose", "Purpose", fig_dir / "eda_default_by_purpose.png", True)
    notes.append(f"Highest-risk purpose is {purpose.index[0]} at {purpose.iloc[0]:.1%}.")

    st = d.groupby("addr_state")["default"].agg(["mean", "size"])
    st = st[st["size"] >= 200]["mean"].sort_values(ascending=False).head(15)
    _bar(st, "Default rate by state (top 15, states with 200+ loans)", "State", fig_dir / "eda_default_by_state.png", True)

    vol = d.groupby("issue_year").size()
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    ax.bar(vol.index.astype(str), vol.values, color=P.ACCENT)
    ax.set_title("Loan volume by issue year (development sample)")
    ax.set_xlabel("Issue year")
    ax.set_ylabel("Loans (count)")
    P.save(fig, fig_dir / "eda_volume_by_year.png")

    mac = macro.copy()
    mac["year"] = pd.to_datetime(mac["date"]).dt.year
    un = mac.groupby("year")["unrate"].mean().reindex(vint.index)
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    ax.plot(vint.index, vint["mean"] * 100, color=P.RED, marker="o", label="Default rate (%)")
    ax.set_ylabel("Default rate (%)")
    ax.set_xlabel("Issue year")
    ax2 = ax.twinx()
    ax2.plot(un.index, un.values, color=P.ACCENT, marker="s", label="Unemployment (%)")
    ax2.set_ylabel("US unemployment rate (%)")
    ax2.grid(False)
    ax.set_title("Default rate by vintage against unemployment at origination")
    P.save(fig, fig_dir / "eda_unemployment_vs_default.png")
    corr_un = float(np.corrcoef(vint["mean"], un.loc[vint.index])[0, 1])
    notes.append(f"Vintage default rate and same-year unemployment correlate at {corr_un:.2f} across "
                 f"{len(vint)} vintages (confounded by grade mix and seasoning).")

    cols = [c for c in RAW_NUMERIC if c in d.columns]
    miss = d[cols].isna().groupby(d["issue_year"]).mean().T
    fig, ax = plt.subplots(figsize=(7, 6))
    im = ax.imshow(miss.values * 100, aspect="auto", cmap="Greys", vmin=0, vmax=100)
    ax.set_xticks(range(miss.shape[1]), miss.columns.astype(str), rotation=45)
    ax.set_yticks(range(miss.shape[0]), miss.index)
    ax.set_title("Missingness by issue year: many fields only exist from 2012")
    ax.set_xlabel("Issue year")
    ax.set_ylabel("Feature")
    ax.grid(False)
    fig.colorbar(im, ax=ax, label="Missing (%)")
    P.save(fig, fig_dir / "eda_missingness.png")
    late = miss.loc["mort_acc"]
    notes.append(f"Fields such as mort_acc are {late.iloc[0]:.0%} missing in {late.index[0]} but "
                 f"{late.iloc[-1]:.0%} missing in {late.index[-1]}, so missingness proxies vintage.")

    num = d[cols + ["fico_mid", "default"]].astype(float)
    cm = num.corr()
    fig, ax = plt.subplots(figsize=(7.5, 6.5))
    im = ax.imshow(cm.values, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(cm)), cm.columns, rotation=90, fontsize=6)
    ax.set_yticks(range(len(cm)), cm.columns, fontsize=6)
    ax.set_title("Correlation of numeric features and default")
    ax.grid(False)
    fig.colorbar(im, ax=ax, label="Pearson correlation")
    P.save(fig, fig_dir / "eda_correlation.png")
    top = cm["default"].drop("default").abs().sort_values(ascending=False).head(3)
    corr_txt = ", ".join(f"{k} ({cm.loc[k, 'default']:+.3f})" for k in top.index)
    notes.append(f"Strongest linear correlates of default: {corr_txt}.")

    lc = d.groupby("grade")["int_rate"].mean()
    notes.append(f"Lending Club charges {lc.iloc[0]:.1%} on grade A and {lc.iloc[-1]:.1%} on grade {lc.index[-1]}.")
    lines = ["# Exploratory analysis", "", f"Sample: {len(d):,} resolved 36-month loans, issued {d.issue_year.min()}-"
             f"{d.issue_year.max()}, overall default rate {d['default'].mean():.1%}"
             + (" (dev_mode sample)." if cfg.dev_mode else "."), "", "## Findings", ""]
    lines += [f"- {n}" for n in notes]
    lines += ["", "## Figures", ""] + [f"![{p.stem}](figures/{p.name})" for p in sorted(fig_dir.glob("eda_*.png"))]
    (cfg.paths.reports / "eda.md").write_text("\n".join(lines) + "\n")
    log.info("EDA done: %d findings, %d figures", len(notes), len(list(fig_dir.glob("eda_*.png"))))


if __name__ == "__main__":
    main()
