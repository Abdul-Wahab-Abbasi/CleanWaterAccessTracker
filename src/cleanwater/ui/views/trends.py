"""Trends tab — complaints over time, inspection backlog, exposure by type."""

from __future__ import annotations

import streamlit as st

from ...config import INSPECTION_OVERDUE_DAYS
from ...pipeline import Analysis
from ...viz import (
    complaint_trend,
    coverage_curve,
    inspection_recency,
    population_at_risk_by_type,
)
from ...viz.theme import Theme
from ..components import chart_card, empty_state, section


def render(analysis: Analysis, theme: Theme) -> None:
    if analysis.is_empty:
        empty_state("No sources match the current filters.")
        return

    st.markdown("### Complaints over time")
    trend = analysis.trend
    if trend.empty:
        st.warning(
            "No dated complaint records are loaded, so the trend cannot be drawn. "
            "Upload a complaints log (columns: `source_id`, `complaint_date`) alongside "
            "the registry to enable it.",
            icon=":material/event_busy:",
        )
    else:
        latest = trend.iloc[-1]
        first_year = trend.head(12)["complaints"].sum()
        last_year = trend.tail(12)["complaints"].sum()
        direction = "up" if last_year > first_year else "down"
        change = abs(last_year - first_year) / max(first_year, 1) * 100

        reading = (
            f"{int(latest['complaints']):,} complaints in {latest['month']:%B %Y}. "
            f"Over the last 12 months, volume is {direction} {change:.0f}% against the 12 months "
            "before. The dashed line is a 3-month average, which smooths the monsoon spike."
        )
        table = (
            trend.assign(month=trend["month"].dt.strftime("%b %Y"))
            .rename(columns={"month": "Month", "complaints": "Complaints", "rolling_3m": "3-month avg"})
            .round({"3-month avg": 1})
        )
        chart_card("Complaints logged per month", complaint_trend(trend, theme), reading, table=table)

    section(
        "Inspection backlog",
        f"A source is treated as overdue once {INSPECTION_OVERDUE_DAYS} days have passed since its "
        "last check. Sources with no date on record are counted at the cap, not ignored.",
    )

    days = analysis.scored["days_effective"]
    overdue = int((days > INSPECTION_OVERDUE_DAYS).sum())
    backlog_table = (
        analysis.scored.groupby("area")
        .agg(
            Sources=("source_id", "count"),
            Overdue=("days_effective", lambda s: int((s > INSPECTION_OVERDUE_DAYS).sum())),
            **{"Median days": ("days_effective", "median"), "Worst gap (days)": ("days_effective", "max")},
        )
        .reset_index()
        .rename(columns={"area": "Locality"})
        .sort_values("Worst gap (days)", ascending=False)
        .round(0)
    )
    chart_card(
        "How stale the inspection record is",
        inspection_recency(analysis.scored, theme),
        f"{overdue:,} of {len(analysis.scored):,} sources in scope are past the inspection window.",
        table=backlog_table,
    )

    section(
        "Where the exposure sits",
        "Population at risk is the served population weighted by how bad the water is — "
        "an unsafe source counts in full, an untested one at 55%, a safe one at zero.",
    )

    type_table = (
        analysis.scored.groupby("source_type")
        .agg(
            Sources=("source_id", "count"),
            **{
                "Population served": ("population_served", "sum"),
                "People at risk": ("people_at_risk", "sum"),
                "Median score": ("urgency_score", "median"),
            },
        )
        .reset_index()
        .rename(columns={"source_type": "Source type"})
        .sort_values("People at risk", ascending=False)
    )
    chart_card(
        "Population exposed by type of source",
        population_at_risk_by_type(analysis.scored, theme),
        "Use this to decide what kind of intervention buys the most coverage — "
        "repairing pumps, testing wells, or extending a piped scheme.",
        table=type_table,
    )

    section(
        "How far a fixed budget reaches",
        "No programme can fix everything at once. Working down the urgency ranking, this shows "
        "the population reached for a given number of interventions.",
    )
    chart_card(
        "Cumulative population reached, worst sources first",
        coverage_curve(analysis.scored, theme),
        "Use the marked points to size a request: they are the number of sources that have to be "
        "repaired or treated to reach half, then four-fifths, of everyone currently at risk.",
        table=(
            analysis.scored.sort_values("urgency_score", ascending=False)
            .head(25)[["source_id", "area", "source_type", "water_quality_status",
                       "functional_status", "people_at_risk", "urgency_score"]]
            .rename(columns={
                "source_id": "Source", "area": "Locality", "source_type": "Type",
                "water_quality_status": "Quality", "functional_status": "Condition",
                "people_at_risk": "People at risk", "urgency_score": "Score",
            })
        ),
        table_label="View the 25 sources at the front of the queue",
    )
