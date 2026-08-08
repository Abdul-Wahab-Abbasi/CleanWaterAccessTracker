"""Matplotlib figures built for decisions, not decoration.

Every function takes an already-scored frame and a :class:`~cleanwater.viz.theme.Theme`
and returns a ``Figure``. Nothing here touches Streamlit, so the same charts
can be exported from a script or a notebook.

Shared conventions:

* one measure per axis — never two y-scales;
* hairline, solid grid on the value axis only;
* a legend whenever two or more series are on screen, plus selective direct
  labels so nothing depends on colour alone;
* labels are only drawn inside a mark when they actually fit.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter

from ..config import AREA_BANDS, INSPECTION_OVERDUE_DAYS, QUALITY_UNSAFE
from .theme import QUALITY_STACK_ORDER, Theme, style_context

#: Ink for text drawn *on top of* a status fill. Status colours are fixed
#: across both themes, so this ink must be too — deriving it from the theme
#: would put white text on the yellow segment in dark mode. Near-black
#: clears 4.5:1 against all four status fills; white does not.
ON_STATUS_INK = "#0b0b0b"

BAR_HEIGHT = 0.52
SEGMENT_GAP = 1.6  # drawn in the surface colour, so it reads as a gap


def _thousands(value: float, _pos: int = 0) -> str:
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if abs(value) >= 1_000:
        return f"{value / 1_000:.0f}k"
    return f"{value:.0f}"


def _despine(ax, keep: tuple[str, ...] = ("left", "bottom")) -> None:
    for side, spine in ax.spines.items():
        spine.set_visible(side in keep)


def _empty_figure(theme: Theme, message: str) -> Figure:
    with style_context(theme):
        fig = Figure(figsize=(9, 3.2))
        ax = fig.subplots()
        ax.axis("off")
        ax.text(
            0.5, 0.5, message,
            ha="center", va="center", color=theme.text_secondary, fontsize=11,
            transform=ax.transAxes,
        )
        fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# 1. Areas ranked by urgency
# ---------------------------------------------------------------------------

def area_urgency_ranking(areas: pd.DataFrame, theme: Theme, top_n: int = 12) -> Figure:
    """Horizontal ranking of localities by urgency score.

    Bar length is the urgency score so the ranking reads monotonically; the
    population actually at risk is direct-labelled at the bar end, because
    that is the number a dispatcher acts on. Critical localities are
    highlighted; everything else stays in the recessive accent.
    """
    if areas.empty:
        return _empty_figure(theme, "No localities in the current selection.")

    view = areas.head(top_n).iloc[::-1]  # highest at the top of the axis
    positions = np.arange(len(view))
    scores = view["area_score"].to_numpy(dtype=float)
    is_critical = view["priority_band"].to_numpy() == "Critical"
    colors = np.where(is_critical, theme.status["critical"], theme.accent)

    height = max(3.4, 0.46 * len(view) + 1.7)
    with style_context(theme):
        fig = Figure(figsize=(9.4, height))
        ax = fig.subplots()
        ax.barh(positions, scores, height=BAR_HEIGHT, color=list(colors), zorder=3)

        ax.set_yticks(positions)
        ax.set_yticklabels(
            [f"{row.area}  ·  {row.district}" for row in view.itertuples()], fontsize=9.5
        )
        ax.set_xlim(0, 108)
        ax.set_xlabel("Urgency score (0–100)")
        ax.set_title("Where to go first — localities ranked by urgency")
        ax.grid(axis="x", zorder=0)
        ax.grid(axis="y", visible=False)
        _despine(ax, keep=("bottom",))

        for pos, score, row in zip(positions, scores, view.itertuples()):
            ax.text(
                score + 2.0, pos,
                f"{score:.0f}  ·  {int(row.people_at_risk):,} at risk",
                va="center", ha="left", fontsize=8.8, color=theme.text_secondary,
            )

        critical_floor = dict(AREA_BANDS)["Critical"]
        handles = [
            Patch(facecolor=theme.status["critical"], label=f"Critical band ({critical_floor:.0f}+)"),
            Patch(facecolor=theme.accent, label="High / Moderate / Low"),
        ]
        ax.legend(
            handles=handles, loc="upper center",
            bbox_to_anchor=(0.5, -0.12 if len(view) > 8 else -0.2), ncols=2,
        )
        fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# 2. Complaints over time
# ---------------------------------------------------------------------------

def complaint_trend(trend: pd.DataFrame, theme: Theme) -> Figure:
    """Monthly complaint volume with a 3-month smoothed trend."""
    if trend is None or trend.empty:
        return _empty_figure(
            theme, "No dated complaint records available — load a complaints log to see the trend."
        )

    months = trend["month"].to_numpy()
    counts = trend["complaints"].to_numpy(dtype=float)
    rolling = trend["rolling_3m"].to_numpy(dtype=float)

    with style_context(theme):
        fig = Figure(figsize=(9.4, 4.4))
        ax = fig.subplots()
        ax.plot(months, counts, color=theme.accent, linewidth=2.0, zorder=3, label="Complaints logged")
        ax.plot(
            months, rolling, color=theme.text_secondary, linewidth=2.0,
            linestyle=(0, (5, 3)), zorder=4, label="3-month average",
        )

        # Direct-label the endpoints only; the axis carries the rest.
        ax.plot(months[-1], counts[-1], marker="o", markersize=8, color=theme.accent,
                markeredgecolor=theme.surface, markeredgewidth=2, zorder=5)
        ax.annotate(
            f"{counts[-1]:,.0f}",
            xy=(months[-1], counts[-1]), xytext=(6, 6), textcoords="offset points",
            color=theme.text_primary, fontsize=9.5, fontweight="bold",
        )

        peak = int(np.argmax(counts))
        if peak != len(counts) - 1:
            ax.annotate(
                f"peak {counts[peak]:,.0f}",
                xy=(months[peak], counts[peak]), xytext=(0, 9), textcoords="offset points",
                color=theme.text_secondary, fontsize=8.8, ha="center",
            )

        # Headroom so the direct label on the final point is never clipped.
        ax.set_ylim(0, float(np.nanmax(counts)) * 1.18)
        ax.set_ylabel("Complaints per month")
        ax.set_title("Community complaints over time")
        ax.grid(axis="y")
        ax.grid(axis="x", visible=False)
        ax.yaxis.set_major_formatter(FuncFormatter(_thousands))
        _despine(ax)
        ax.legend(loc="upper left", ncols=2)
        fig.autofmt_xdate(rotation=0, ha="center")
        fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# 3. Status mix across areas
# ---------------------------------------------------------------------------

def status_distribution(scored: pd.DataFrame, theme: Theme, top_n: int = 12) -> Figure:
    """Share of safe / needs-inspection / unsafe sources, locality by locality."""
    if scored.empty:
        return _empty_figure(theme, "No sources in the current selection.")

    counts = (
        pd.crosstab(scored["area"], scored["water_quality_status"])
        .reindex(columns=QUALITY_STACK_ORDER, fill_value=0)
    )
    shares = counts.div(counts.sum(axis=1).replace(0, np.nan), axis=0).fillna(0) * 100
    shares = shares.sort_values(QUALITY_UNSAFE, ascending=False).head(top_n).iloc[::-1]
    counts = counts.loc[shares.index]

    positions = np.arange(len(shares))
    colors = theme.quality_colors
    height = max(3.4, 0.46 * len(shares) + 1.7)

    with style_context(theme):
        fig = Figure(figsize=(9.4, height))
        ax = fig.subplots()
        left = np.zeros(len(shares))
        for status in QUALITY_STACK_ORDER:
            values = shares[status].to_numpy(dtype=float)
            ax.barh(
                positions, values, left=left, height=BAR_HEIGHT,
                color=colors[status], label=status, zorder=3,
                edgecolor=theme.surface, linewidth=SEGMENT_GAP,
            )
            # Only label a segment wide enough to hold the text.
            for pos, value, start in zip(positions, values, left):
                if value >= 11:
                    ax.text(
                        start + value / 2, pos, f"{value:.0f}%",
                        ha="center", va="center", fontsize=8.4,
                        color=ON_STATUS_INK, fontweight="bold",
                    )
            left = left + values

        ax.set_yticks(positions)
        ax.set_yticklabels(
            [f"{area}  ({int(counts.loc[area].sum())})" for area in shares.index], fontsize=9.5
        )
        ax.set_xlim(0, 100)
        ax.set_xlabel("Share of sources (%)  ·  locality total in brackets")
        ax.set_title("Water-quality status mix by locality")
        ax.grid(visible=False)
        _despine(ax, keep=())
        ax.tick_params(axis="x", labelbottom=True)
        ax.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, -0.10 if len(shares) > 8 else -0.18), ncols=4,
        )
        fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# 4. Exposure by source type
# ---------------------------------------------------------------------------

def population_at_risk_by_type(scored: pd.DataFrame, theme: Theme) -> Figure:
    """Which kinds of infrastructure are exposing the most people."""
    if scored.empty:
        return _empty_figure(theme, "No sources in the current selection.")

    grouped = (
        scored.groupby("source_type")["people_at_risk"].sum().sort_values(ascending=False)
    )
    if grouped.empty or grouped.sum() == 0:
        return _empty_figure(theme, "No population currently at risk in this selection.")

    positions = np.arange(len(grouped))
    values = grouped.to_numpy(dtype=float)

    with style_context(theme):
        fig = Figure(figsize=(9.4, 4.4))
        ax = fig.subplots()
        ax.bar(positions, values, width=0.58, color=theme.accent, zorder=3)
        ax.set_xticks(positions)
        ax.set_xticklabels(
            [label.replace(" ", "\n", 1) for label in grouped.index], fontsize=9
        )
        ax.set_ylabel("People at risk")
        ax.set_title("Population exposed, by type of water source")
        ax.grid(axis="y")
        ax.grid(axis="x", visible=False)
        ax.yaxis.set_major_formatter(FuncFormatter(_thousands))
        ax.set_ylim(0, values.max() * 1.16)
        _despine(ax)

        for pos, value in zip(positions, values):
            ax.text(
                pos, value + values.max() * 0.025, f"{value:,.0f}",
                ha="center", va="bottom", fontsize=9, color=theme.text_secondary,
            )
        fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# 5. Inspection backlog
# ---------------------------------------------------------------------------

def inspection_recency(scored: pd.DataFrame, theme: Theme) -> Figure:
    """How stale the inspection record is, against the overdue threshold."""
    if scored.empty:
        return _empty_figure(theme, "No sources in the current selection.")

    days = scored["days_effective"].to_numpy(dtype=float)
    days = days[np.isfinite(days)]
    if days.size == 0:
        return _empty_figure(theme, "No inspection dates available.")

    with style_context(theme):
        fig = Figure(figsize=(9.4, 4.2))
        ax = fig.subplots()
        bins = np.linspace(0, max(days.max(), INSPECTION_OVERDUE_DAYS * 2), 26)
        # Softer than the accent: a histogram is a large block of fill, and a
        # fully saturated one shouts over the threshold rule that matters.
        ax.hist(days, bins=bins, color=theme.neutral_mark, zorder=3,
                edgecolor=theme.surface, linewidth=SEGMENT_GAP)

        ax.axvline(
            INSPECTION_OVERDUE_DAYS, color=theme.status["critical"],
            linewidth=2.0, zorder=4,
        )
        overdue_share = float(np.mean(days > INSPECTION_OVERDUE_DAYS) * 100)
        ax.annotate(
            f"Overdue past {INSPECTION_OVERDUE_DAYS} days\n{overdue_share:.0f}% of sources",
            xy=(INSPECTION_OVERDUE_DAYS, ax.get_ylim()[1] * 0.92),
            xytext=(10, 0), textcoords="offset points",
            color=theme.text_primary, fontsize=9, fontweight="bold", va="top",
        )

        ax.set_xlabel("Days since last inspection  (never-inspected sources counted at the cap)")
        ax.set_ylabel("Number of sources")
        ax.set_title("Inspection backlog")
        ax.grid(axis="y")
        ax.grid(axis="x", visible=False)
        _despine(ax)
        fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# 6. How far a fixed budget reaches
# ---------------------------------------------------------------------------

COVERAGE_MILESTONES = (0.5, 0.8)


def coverage_curve(scored: pd.DataFrame, theme: Theme) -> Figure:
    """How many people you reach by fixing sources in priority order.

    A budget is always finite, so the question is never "fix everything" but
    "how far does fixing thirty sources get us?". Working down the urgency
    ranking, this plots the cumulative population reached, and marks how
    many sources it takes to cover half and four-fifths of everyone at risk.
    """
    if scored.empty:
        return _empty_figure(theme, "No sources in the current selection.")

    ordered = scored.sort_values("urgency_score", ascending=False)
    cumulative = np.cumsum(ordered["people_at_risk"].to_numpy(dtype=float))
    total = float(cumulative[-1])
    if total <= 0:
        return _empty_figure(theme, "No population currently at risk in this selection.")

    count = np.arange(1, len(cumulative) + 1)

    with style_context(theme):
        fig = Figure(figsize=(9.4, 4.6))
        ax = fig.subplots()
        ax.plot(count, cumulative, color=theme.accent, linewidth=2.0, zorder=4)
        ax.fill_between(count, cumulative, color=theme.accent, alpha=0.10, zorder=2)

        for fraction in COVERAGE_MILESTONES:
            target = total * fraction
            needed = int(np.searchsorted(cumulative, target) + 1)
            ax.plot(
                [needed], [target], marker="o", markersize=9, color=theme.status["critical"],
                markeredgecolor=theme.surface, markeredgewidth=2, zorder=5,
            )
            ax.annotate(
                f"{needed} sources → {fraction:.0%}\n({target:,.0f} people)",
                xy=(needed, target), xytext=(12, -6), textcoords="offset points",
                fontsize=9, color=theme.text_primary, linespacing=1.35, va="top",
            )

        ax.set_xlim(0, len(cumulative))
        ax.set_ylim(0, total * 1.08)
        ax.set_xlabel("Sources repaired or treated, worst first")
        ax.set_ylabel("Cumulative people reached")
        ax.set_title("How far a fixed budget reaches")
        ax.grid(axis="y")
        ax.grid(axis="x", visible=False)
        ax.yaxis.set_major_formatter(FuncFormatter(_thousands))
        _despine(ax)
        fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# 7. Score composition for one locality
# ---------------------------------------------------------------------------

def score_breakdown(area_row: pd.Series, theme: Theme) -> Figure:
    """Show which components produced a locality's urgency score."""
    labels = ["Water quality", "Population exposed", "Overdue inspection", "Complaints", "Breakdown"]
    keys = ["score_quality", "score_population", "score_inspection", "score_complaints", "score_functionality"]
    values = np.array([float(area_row.get(key, 0.0)) for key in keys])
    caps = np.array([40, 25, 15, 12, 8], dtype=float)

    positions = np.arange(len(labels))[::-1]
    with style_context(theme):
        fig = Figure(figsize=(8.6, 3.4))
        ax = fig.subplots()
        ax.barh(positions, caps, height=BAR_HEIGHT, color=theme.grid, zorder=2)
        ax.barh(positions, values, height=BAR_HEIGHT, color=theme.accent, zorder=3)
        ax.set_yticks(positions)
        ax.set_yticklabels(labels, fontsize=9.5)
        ax.set_xlim(0, 44)
        ax.set_xlabel("Points contributed (bar shows the maximum available)")
        ax.set_title("What is driving this score")
        ax.grid(visible=False)
        _despine(ax, keep=())
        ax.tick_params(axis="x", labelbottom=True)
        for pos, value, cap in zip(positions, values, caps):
            ax.text(
                cap + 1.0, pos, f"{value:.1f} / {cap:.0f}",
                va="center", ha="left", fontsize=8.8, color=theme.text_secondary,
            )
        legend = [
            Line2D([], [], color=theme.accent, linewidth=8, label="Points earned"),
            Line2D([], [], color=theme.grid, linewidth=8, label="Maximum available"),
        ]
        ax.legend(handles=legend, loc="lower right", bbox_to_anchor=(1.0, -0.34), ncols=2)
        fig.tight_layout()
    return fig
