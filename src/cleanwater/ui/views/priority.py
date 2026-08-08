"""Action report tab — the plain-text brief and the locality drill-down."""

from __future__ import annotations

from datetime import datetime

import streamlit as st

from ...analysis.report import recommend_actions
from ...config import REPORT_TOP_N
from ...pipeline import Analysis
from ...viz import score_breakdown
from ...viz.theme import Theme
from ..components import badge, empty_state, section


def render(analysis: Analysis, theme: Theme) -> None:
    if analysis.is_empty:
        empty_state("No sources match the current filters, so there is nothing to prioritise.")
        return

    st.markdown("### Priority action report")
    st.markdown(
        '<p class="cw-caption">Generated automatically from the records in scope. Plain text, so '
        'it can be pasted straight into an email, a WhatsApp message or a situation report.</p>',
        unsafe_allow_html=True,
    )

    left, right = st.columns([1, 3])
    with left:
        top_n = st.number_input(
            "Locations to name", min_value=3, max_value=15, value=REPORT_TOP_N, step=1,
            key="report_top_n",
        )

    report = analysis.report_text(top_n=int(top_n))
    st.code(report, language="text")

    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    st.download_button(
        "Download report (.txt)",
        data=report,
        file_name=f"cleanwater-priority-report-{stamp}.txt",
        mime="text/plain",
        type="primary",
    )

    section(
        "Why is this locality on the list?",
        "Pick a locality to see which components produced its score and what the tool "
        "recommends doing about it.",
    )

    areas = analysis.areas
    choices = areas["area"].tolist()
    selected = st.selectbox(
        "Locality", choices, index=0, key="priority_area",
        format_func=lambda name: (
            f"#{int(areas.loc[areas['area'] == name, 'rank'].iloc[0])}  {name}  "
            f"({areas.loc[areas['area'] == name, 'area_score'].iloc[0]:.0f}/100)"
        ),
    )

    row = areas[areas["area"] == selected].iloc[0]
    sources = analysis.scored[analysis.scored["area"] == selected]

    header_left, header_right = st.columns([2, 3])
    with header_left:
        st.markdown(
            f"#### {row['area']} &nbsp; {badge(str(row['priority_band']))}",
            unsafe_allow_html=True,
        )
        st.markdown(
            f'<p class="cw-caption">{row["district"]}, {row["province"]} · rank '
            f'{int(row["rank"])} of {len(areas)}</p>',
            unsafe_allow_html=True,
        )
        st.metric("Urgency score", f"{row['area_score']:.0f}/100")
        st.metric("People at risk", f"{int(row['people_at_risk']):,}",
                  help=f"of {int(row['population_served']):,} people served in this locality")
    with header_right:
        st.pyplot(score_breakdown(row, theme), use_container_width=True)

    st.markdown("**Recommended action**")
    for action in recommend_actions(row, sources):
        st.markdown(f"- {action}")

    st.markdown("**Sources in this locality, worst first**")
    table = (
        sources.sort_values("urgency_score", ascending=False)[
            ["source_id", "source_type", "water_quality_status", "contaminant",
             "functional_status", "population_served", "complaint_count",
             "days_effective", "urgency_score", "priority_band", "top_driver"]
        ]
        .rename(
            columns={
                "source_id": "Source", "source_type": "Type",
                "water_quality_status": "Quality", "contaminant": "Contaminant",
                "functional_status": "Condition", "population_served": "Population",
                "complaint_count": "Complaints", "days_effective": "Days since check",
                "urgency_score": "Score", "priority_band": "Band", "top_driver": "Main driver",
            }
        )
    )
    st.dataframe(table, use_container_width=True, hide_index=True)
