"""Data quality tab — exactly what the cleaner changed, and what it could not fix.

Field staff have to be able to trust the numbers. This tab is the receipt:
every repair the pipeline applied, and the records that still need a human.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ...config import QUALITY_UNKNOWN
from ...pipeline import Analysis
from ...viz.theme import Theme
from ..components import section


def render(analysis: Analysis, theme: Theme) -> None:
    report = analysis.cleaning_report

    st.markdown("### What the cleaner changed")
    st.markdown(
        '<p class="cw-caption">Field registries arrive with blank cells, four date layouts and '
        'six spellings of "not working". Every repair below was applied with Pandas and is '
        'listed so nothing happens invisibly.</p>',
        unsafe_allow_html=True,
    )

    tiles = st.columns(4)
    tiles[0].metric("Rows read", f"{report.rows_in:,}")
    tiles[1].metric("Rows usable", f"{report.rows_out:,}",
                    delta=f"-{report.rows_dropped}" if report.rows_dropped else None,
                    delta_color="inverse")
    tiles[2].metric("Repairs applied", f"{report.total_fixes:,}")
    tiles[3].metric(
        "Localities recognised",
        f"{analysis.clean['area'].nunique():,}",
        help="After casing and whitespace were standardised, so one locality is not counted twice.",
    )

    st.write("")
    st.dataframe(report.to_frame(), use_container_width=True, hide_index=True)

    section(
        "Records that still need a human",
        "The cleaner makes conservative choices — it never invents a water-quality result. "
        "These rows are carried into the analysis with the worst-case assumption noted.",
    )

    clean = analysis.clean
    flags = pd.DataFrame(
        [
            {
                "Issue": "Water quality not recorded",
                "Rows": int((clean["water_quality_status"] == QUALITY_UNKNOWN).sum()),
                "How it is handled": "Counted as 45% exposed — neither dismissed nor treated as contaminated.",
            },
            {
                "Issue": "No inspection date on record",
                "Rows": int(clean["inspection_date_missing"].sum()),
                "How it is handled": "Treated as never inspected, which is the worst case for scoring.",
            },
            {
                "Issue": "Population served was blank or zero",
                "Rows": int(clean["population_imputed"].sum()),
                "How it is handled": "Filled with the median of the same locality, then the same source type.",
            },
            {
                "Issue": "No coordinates",
                "Rows": int(clean["latitude"].isna().sum()),
                "How it is handled": "Excluded from the map only; still fully scored and ranked.",
            },
        ]
    )
    st.dataframe(flags, use_container_width=True, hide_index=True)

    unresolved = clean[
        (clean["water_quality_status"] == QUALITY_UNKNOWN)
        | clean["inspection_date_missing"]
        | clean["population_imputed"]
    ]
    if not unresolved.empty:
        with st.expander(f"List the {len(unresolved):,} affected records"):
            st.dataframe(
                unresolved[
                    ["source_id", "area", "source_type", "water_quality_status",
                     "last_inspection_date", "population_served", "complaint_count",
                     "inspection_date_missing", "population_imputed"]
                ].rename(
                    columns={
                        "source_id": "Source", "area": "Locality", "source_type": "Type",
                        "water_quality_status": "Quality", "last_inspection_date": "Last inspected",
                        "population_served": "Population", "complaint_count": "Complaints",
                        "inspection_date_missing": "Date missing", "population_imputed": "Population estimated",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )

    section("Raw file, as uploaded", "The first 50 rows exactly as they were read, before any cleaning.")
    st.dataframe(analysis.raw.head(50), use_container_width=True, hide_index=True)
