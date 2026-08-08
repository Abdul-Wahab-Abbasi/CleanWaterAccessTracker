"""Chart palette and Matplotlib styling.

Two themes are defined, both deliberately stepped for their own surface
rather than one being an automatic inversion of the other. Colour is used
for one of two jobs only:

* **status** — safe / needs inspection / unsafe / unknown, and the urgency
  bands. These hues mean something and are never reused for identity.
* **emphasis** — one accent for the rows that matter, a recessive neutral
  for the rest.

The pairs actually rendered were checked for colour-vision separation; the
low-contrast status yellow is always accompanied by a visible text label,
and every chart has a table twin in the app.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import matplotlib as mpl

from ..config import (
    QUALITY_NEEDS_INSPECTION,
    QUALITY_SAFE,
    QUALITY_UNKNOWN,
    QUALITY_UNSAFE,
)


@dataclass(frozen=True)
class Theme:
    """Every colour a chart is allowed to use, in one place."""

    name: str
    surface: str
    text_primary: str
    text_secondary: str
    muted: str
    grid: str
    axis: str
    accent: str          # emphasis / single-series colour
    neutral_mark: str    # the recessive "everything else" mark
    status: dict = field(default_factory=dict)

    @property
    def quality_colors(self) -> dict[str, str]:
        return {
            QUALITY_SAFE: self.status["good"],
            QUALITY_NEEDS_INSPECTION: self.status["warning"],
            QUALITY_UNSAFE: self.status["critical"],
            QUALITY_UNKNOWN: self.muted,
        }


LIGHT = Theme(
    name="light",
    surface="#fcfcfb",
    text_primary="#0b0b0b",
    text_secondary="#52514e",
    muted="#898781",
    grid="#e1e0d9",
    axis="#c3c2b7",
    accent="#2a78d6",
    neutral_mark="#5598e7",   # blue 350 — softer than the accent, still 3.4:1 on the surface
    status={"good": "#0ca30c", "warning": "#fab219", "serious": "#ec835a", "critical": "#d03b3b"},
)

DARK = Theme(
    name="dark",
    surface="#1a1a19",
    text_primary="#ffffff",
    text_secondary="#c3c2b7",
    muted="#898781",
    grid="#2c2c2a",
    axis="#383835",
    accent="#3987e5",
    neutral_mark="#256abf",   # blue 500 — the dark-surface equivalent
    status={"good": "#0ca30c", "warning": "#fab219", "serious": "#ec835a", "critical": "#d03b3b"},
)

THEMES = {"light": LIGHT, "dark": DARK}

#: Order in which quality categories are stacked, best to worst.
QUALITY_STACK_ORDER = [QUALITY_SAFE, QUALITY_NEEDS_INSPECTION, QUALITY_UNSAFE, QUALITY_UNKNOWN]


def get_theme(name: str = "light") -> Theme:
    return THEMES.get(str(name).lower(), LIGHT)


def apply_theme(theme: Theme) -> dict:
    """Return an rcParams dict for the given theme.

    Grid and axis rules are solid hairlines one shade off the surface; text
    always wears an ink colour, never a series colour.
    """
    return {
        "figure.facecolor": theme.surface,
        "axes.facecolor": theme.surface,
        "savefig.facecolor": theme.surface,
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "DejaVu Sans", "Arial", "sans-serif"],
        "font.size": 10,
        "text.color": theme.text_primary,
        "axes.labelcolor": theme.text_secondary,
        "axes.titlecolor": theme.text_primary,
        "axes.titlesize": 12.5,
        "axes.titleweight": "bold",
        "axes.titlepad": 14,
        "axes.labelsize": 10,
        "axes.edgecolor": theme.axis,
        "axes.linewidth": 0.8,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": theme.grid,
        "grid.linewidth": 0.8,
        "grid.linestyle": "-",
        "xtick.color": theme.muted,
        "ytick.color": theme.muted,
        "xtick.labelcolor": theme.text_secondary,
        "ytick.labelcolor": theme.text_secondary,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "legend.frameon": False,
        "legend.fontsize": 9,
        "legend.labelcolor": theme.text_secondary,
        "figure.autolayout": False,
        "figure.dpi": 120,
    }


def style_context(theme: Theme):
    """Context manager applying the theme to a block of chart code."""
    return mpl.rc_context(apply_theme(theme))
