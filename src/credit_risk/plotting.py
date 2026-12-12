"""Shared matplotlib style for report figures."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ACCENT = "#1f4e79"
RED = "#b4443c"
GREEN = "#3d7a4f"
GREY = "#6b7280"
LIGHT = "#d1d5db"


def style() -> None:
    """Apply a restrained report style."""
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 130, "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": "#e5e7eb", "grid.linewidth": 0.6, "axes.edgecolor": GREY,
        "axes.titlesize": 11, "axes.titleweight": "bold", "axes.labelsize": 9, "xtick.labelsize": 8,
        "ytick.labelsize": 8, "font.family": "sans-serif", "legend.frameon": False,
    })


def save(fig: plt.Figure, path: Path) -> None:
    """Save a figure as PNG and close it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
