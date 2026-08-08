"""Sources tab — search the register, see it on a map, export the worklist."""

from __future__ import annotations

from datetime import datetime

import pandas as pd
import streamlit as st

from ...pipeline import Analysis
from ...viz.theme import Theme
from ..components import empty_state, section

DISPLAY_COLUMNS = {
    "source_id": "Source",
    "area": "Locality",
    "district": "District",
    "source_type": "Type",
    "water_quality_status": "Quality",
    "contaminant": "Contaminant",
    "functional_status": "Condition",
    "last_inspection_date": "Last inspected",
    "days_effective": "Days since check",
    "population_served": "Population",
    "complaint_count": "Complaints",
    "urgency_score": "Score",
    "priority_band": "Band",
    "top_driver": "Main driver",
}


def render(analysis: Analysis, theme: Theme) -> None:
    if analysis.is_empty:
        empty_state("No sources match the current filters.")
        return

    scored = analysis.scored

    st.markdown("### Source register")
    st.markdown(
        '<p class="cw-caption">Every cleaned record in scope, scored and sorted worst first. '
        'Search by source ID, locality or contaminant.</p>',
        unsafe_allow_html=True,
    )

    left, right = st.columns([3, 1])
    with left:
        query = st.text_input("Search", placeholder="e.g. PK-0121, Mithi, Arsenic", key="source_query")
    with right:
        band = st.selectbox(
            "Priority band", ["All", "Critical", "High", "Moderate", "Low"], key="source_band"
        )

    view = scored.copy()
    if query:
        needle = query.strip().lower()
        haystack = (
            view["source_id"].astype(str).str.lower()
            + " " + view["area"].astype(str).str.lower()
            + " " + view["district"].astype(str).str.lower()
            + " " + view["contaminant"].astype(str).str.lower()
            + " " + view["source_type"].astype(str).str.lower()
        )
        view = view[haystack.str.contains(needle, regex=False)]
    if band != "All":
        view = view[view["priority_band"] == band]

    if view.empty:
        empty_state("Nothing matches that search.")
        return

    table = (
        view.sort_values("urgency_score", ascending=False)[list(DISPLAY_COLUMNS)]
        .rename(columns=DISPLAY_COLUMNS)
    )
    table["Last inspected"] = pd.to_datetime(table["Last inspected"]).dt.strftime("%d %b %Y").fillna("—")

    st.caption(f"{len(table):,} source(s) shown")
    st.dataframe(
        table,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Score": st.column_config.ProgressColumn(
                "Score", min_value=0, max_value=100, format="%.0f"
            ),
        },
    )

    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    st.download_button(
        "Download this worklist (.csv)",
        data=table.to_csv(index=False).encode("utf-8"),
        file_name=f"cleanwater-worklist-{stamp}.csv",
        mime="text/csv",
    )

    located = view.dropna(subset=["latitude", "longitude"])
    if not located.empty:
        section(
            "On the map",
            "Marker size is the population at risk. Coordinates come straight from the "
            "register, so anything mis-typed in the field will show up here.",
        )
        map_frame = located.rename(columns={"latitude": "lat", "longitude": "lon"})[
            ["lat", "lon", "people_at_risk"]
        ].copy()
        map_frame["size"] = (map_frame["people_at_risk"].clip(lower=1) ** 0.5) * 6
        st.map(map_frame, size="size", color="#d03b3b")
