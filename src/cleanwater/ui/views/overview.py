"""Overview tab — the situation at a glance, and where to go first."""

from __future__ import annotations

import streamlit as st

from ...pipeline import Analysis
from ...viz import area_urgency_ranking, status_distribution
from ...viz.theme import Theme
from ..components import chart_card, empty_state, section, stat_tiles

HEADLINE_STATS = [
    "people_on_unsafe_water",
    "avg_population_per_unsafe_source",
    "pct_overdue_inspection",
    "pct_broken",
]
SECONDARY_STATS = [
    "people_on_untested_water",
    "median_days_since_inspection",
    "total_complaints",
    "weighted_mean_urgency",
]


def render(analysis: Analysis, theme: Theme) -> None:
    if analysis.is_empty:
        empty_state("No sources match the current filters. Widen the filter row above.")
        return

    st.markdown("### Situation summary")
    st.markdown(
        '<p class="cw-caption">Computed with NumPy over the cleaned records currently in scope. '
        'Hover any tile for the question it answers.</p>',
        unsafe_allow_html=True,
    )
    stat_tiles(analysis.stats, HEADLINE_STATS)
    st.write("")
    stat_tiles(analysis.stats, SECONDARY_STATS)

    areas = analysis.areas
    section(
        "Where to go first",
        "Localities ranked by urgency score. The score is a population-weighted mean of "
        "every source in the locality, so a large scheme in trouble outranks a single "
        "failing hand pump.",
    )

    top_n = st.slider(
        "Localities to show", min_value=5, max_value=max(5, len(areas)),
        value=min(12, len(areas)), key="overview_top_n",
    )

    ranking_table = areas.head(top_n)[
        ["rank", "area", "district", "area_score", "priority_band", "people_at_risk",
         "population_served", "sources", "unsafe_sources", "broken_sources", "complaints", "top_driver"]
    ].rename(
        columns={
            "rank": "#", "area": "Locality", "district": "District",
            "area_score": "Urgency", "priority_band": "Band",
            "people_at_risk": "People at risk", "population_served": "Population served",
            "sources": "Sources", "unsafe_sources": "Unsafe", "broken_sources": "Out of service",
            "complaints": "Complaints", "top_driver": "Main driver",
        }
    )

    chart_card(
        "Localities ranked by urgency",
        area_urgency_ranking(areas, theme, top_n=top_n),
        (
            f"{int((areas['priority_band'] == 'Critical').sum())} localities sit in the critical "
            f"band. The figure beside each bar is the population currently at risk — that is the "
            "number to act on."
        ),
        table=ranking_table,
    )

    quality_table = (
        analysis.scored.pivot_table(
            index="area", columns="water_quality_status", values="source_id",
            aggfunc="count", fill_value=0,
        )
        .reset_index()
        .rename(columns={"area": "Locality"})
    )

    chart_card(
        "Water-quality status mix by locality",
        status_distribution(analysis.scored, theme, top_n=top_n),
        (
            "Sorted by the share of contaminated sources. A locality with a small number of "
            "sources can show an alarming percentage — the count in brackets keeps that honest."
        ),
        table=quality_table,
    )
