"""Method tab — the scoring model, written out for anyone who has to defend it."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ...config import (
    AREA_BANDS,
    FUNCTIONAL_RISK_FACTOR,
    INSPECTION_OVERDUE_DAYS,
    INSPECTION_SATURATION_DAYS,
    PRIORITY_BANDS,
    QUALITY_RISK_FACTOR,
    SCORE_WEIGHTS,
)
from ...pipeline import Analysis
from ...viz.theme import Theme
from ..components import section

COMPONENT_NOTES = {
    "quality": (
        "Water quality",
        "Unsafe counts in full; Needs Inspection at 55%; an unrecorded result at 45%; Safe at zero.",
    ),
    "population": (
        "Population exposed",
        "Served population multiplied by the quality risk factor, then log-scaled so one very "
        "large scheme cannot flatten every other locality.",
    ),
    "inspection": (
        "Time since last inspection",
        f"Rises linearly and saturates at {INSPECTION_SATURATION_DAYS} days. Sources with no "
        "date on record are placed at the cap.",
    ),
    "complaints": (
        "Complaint pressure",
        "Complaints per 1,000 people served, capped at the 90th percentile so one loud "
        "settlement does not dominate.",
    ),
    "functionality": (
        "Whether it works",
        "Broken counts in full, partially working at half, an unrecorded condition at 35%.",
    ),
}


def render(analysis: Analysis, theme: Theme) -> None:
    st.markdown("### How the urgency score is built")
    st.markdown(
        '<p class="cw-caption">Every source scores out of 100. Nothing here is hidden — the '
        'weights below are the ones actually used, read straight from the configuration.</p>',
        unsafe_allow_html=True,
    )

    components = pd.DataFrame(
        [
            {
                "Component": COMPONENT_NOTES[key][0],
                "Max points": points,
                "How it is measured": COMPONENT_NOTES[key][1],
            }
            for key, points in SCORE_WEIGHTS.items()
        ]
    )
    st.dataframe(components, use_container_width=True, hide_index=True)

    st.markdown(
        f"An **area's** score is the *population-weighted mean* of its sources. That is the "
        f"single most important choice in the model: it stops a contaminated hand pump serving "
        f"40 people from outranking a failing scheme serving 4,000, which is exactly the mistake "
        f"a simple average makes."
    )

    section("Risk factors", "The share of a source's served population treated as exposed.")
    left, right = st.columns(2)
    with left:
        st.markdown("**By water quality**")
        st.dataframe(
            pd.DataFrame(
                {"Status": list(QUALITY_RISK_FACTOR), "Exposed share": list(QUALITY_RISK_FACTOR.values())}
            ),
            use_container_width=True, hide_index=True,
        )
    with right:
        st.markdown("**By physical condition**")
        st.dataframe(
            pd.DataFrame(
                {"Condition": list(FUNCTIONAL_RISK_FACTOR), "Risk factor": list(FUNCTIONAL_RISK_FACTOR.values())}
            ),
            use_container_width=True, hide_index=True,
        )

    section(
        "Priority bands",
        "Sources and localities use different thresholds on purpose. An area score is an average, "
        "so it is naturally compressed toward the middle — a locality averaging 60 is in far worse "
        "shape than a single source scoring 60.",
    )
    bands = pd.DataFrame(
        {
            "Band": [name for name, _ in PRIORITY_BANDS],
            "Source score from": [floor for _, floor in PRIORITY_BANDS],
            "Locality score from": [floor for _, floor in AREA_BANDS],
        }
    )
    st.dataframe(bands, use_container_width=True, hide_index=True)

    section("Assumptions worth arguing with")
    st.markdown(
        f"""
- **A source is overdue after {INSPECTION_OVERDUE_DAYS} days.** Change this if your programme
  runs on a different inspection cycle.
- **An unrecorded water-quality result is not the same as a safe one.** It carries 45% exposure,
  which keeps untested sources visible without treating them as confirmed contamination.
- **A missing inspection date means "never inspected".** The alternative — ignoring those rows —
  hides exactly the sources nobody is looking at.
- **Complaints are normalised per 1,000 people.** Raw counts would bury small settlements.
- **Nothing here replaces a field visit.** The report ranks where to look first; it does not
  confirm what you will find.
        """
    )

    section("Where the numbers come from")
    st.markdown(
        """
| Layer | Module | Does |
|---|---|---|
| Loading | `cleanwater.data.loader` | Reads CSVs, normalises headers, validates required columns |
| Cleaning | `cleanwater.data.cleaning` | Pandas repairs, each one recorded in the audit trail |
| Statistics | `cleanwater.analysis.statistics` | NumPy headline figures |
| Scoring | `cleanwater.analysis.scoring` | NumPy urgency model and the area rollup |
| Report | `cleanwater.analysis.report` | The plain-text priority brief |
| Charts | `cleanwater.viz.charts` | Matplotlib figures |
| Interface | `cleanwater.ui` | This Streamlit app |
        """
    )
