"""Shared chart style, so every figure in the project reads the same way.

ESI is an ordered scale, so it uses one blue hue from dark (ESI 1, most urgent)
to light (ESI 5). The ramp was checked for monotone lightness, visible steps
between levels, and contrast against the chart background.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_SECONDARY = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
BASELINE = "#c3c2b7"

BLUE = "#2a78d6"
RED = "#d03b3b"

ESI_LEVELS = [1, 2, 3, 4, 5]
ESI_COLORS = {1: "#0d366b", 2: "#1c5cab", 3: "#2a78d6", 4: "#5598e7", 5: "#86b6ef"}

# Magnitude: one hue, light to dark. Polarity: two hues around a neutral midpoint.
SEQUENTIAL = LinearSegmentedColormap.from_list(
    "redflag_sequential", ["#f4f8fd", "#cde2fb", "#86b6ef", "#2a78d6", "#184f95", "#0d366b"]
)
DIVERGING = LinearSegmentedColormap.from_list(
    "redflag_diverging", ["#0d366b", "#2a78d6", "#cde2fb", "#f0efec", "#f6c6c0", "#e34948", "#8f1d1d"]
)

IMAGES = Path("../images")


def setup() -> None:
    """Apply the project chart style."""
    mpl.rcParams.update({
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "figure.dpi": 110,
        "savefig.dpi": 150,
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "DejaVu Sans", "Arial"],
        "font.size": 10,
        "text.color": INK,
        "axes.labelcolor": INK_SECONDARY,
        "axes.edgecolor": BASELINE,
        "axes.titlesize": 12,
        "axes.titleweight": "semibold",
        "axes.titlelocation": "left",
        "axes.titlepad": 12,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": False,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.labelcolor": INK_SECONDARY,
        "ytick.labelcolor": INK_SECONDARY,
        "legend.frameon": False,
    })


def save(fig, name: str) -> Path:
    """Save a figure into images/ and return its path."""
    IMAGES.mkdir(exist_ok=True)
    path = IMAGES / f"{name}.png"
    fig.savefig(path, bbox_inches="tight")
    return path


def percent_axis(axis) -> None:
    """Format a 0-100 axis with a percent sign."""
    axis.set_major_formatter(mpl.ticker.FuncFormatter(lambda value, _: f"{value:g}%"))


__all__ = [
    "BLUE", "DIVERGING", "ESI_COLORS", "ESI_LEVELS", "GRID", "INK", "INK_SECONDARY",
    "MUTED", "RED", "SEQUENTIAL", "SURFACE", "percent_axis", "plt", "save", "setup",
]
