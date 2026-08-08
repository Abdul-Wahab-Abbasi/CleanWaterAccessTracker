"""The Streamlit application shell: sidebar, filter row, tabs.

This module owns layout and nothing else. Every number on screen comes from
:mod:`cleanwater.pipeline`; every chart comes from :mod:`cleanwater.viz`.
"""

from __future__ import annotations

import streamlit as st

from ..config import QUALITY_LEVELS
from ..data.loader import DatasetError
from ..viz.theme import get_theme
from .components import page_style
from .state import (
    SESSION_LABEL,
    Filters,
    build_mask,
    current_analysis,
    has_data,
    load_sample_into_session,
    load_upload_into_session,
    options,
)
from .views import data_quality, method, overview, priority, sources, trends

PAGE_TITLE = "CleanWater Access Tracker"
PAGE_ICON = ":material/water_drop:"


def _configure_page() -> None:
    st.set_page_config(
        page_title=PAGE_TITLE,
        page_icon="💧",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    page_style()


def _sidebar() -> str:
    """Render the sidebar; returns the selected chart theme name."""
    with st.sidebar:
        st.markdown("## 💧 CleanWater")
        st.caption("Water-source monitoring for NGOs and local councils")

        st.markdown("### 1 · Load data")
        if st.button("Use the sample dataset", use_container_width=True, type="primary"):
            load_sample_into_session()

        with st.expander("Upload your own CSV", expanded=not has_data()):
            registry = st.file_uploader(
                "Water-source registry (required)",
                type=["csv"],
                help=(
                    "Needs at least: area, water_quality_status, population_served. "
                    "Also understood: source_id, district, province, source_type, contaminant, "
                    "functional_status, last_inspection_date, complaint_count, latitude, longitude."
                ),
            )
            complaints = st.file_uploader(
                "Complaints log (optional)",
                type=["csv"],
                help="Dated complaints — columns `source_id` and `complaint_date`. Enables the trend chart.",
            )
            if registry is not None and st.button("Load uploaded files", use_container_width=True):
                try:
                    load_upload_into_session(registry, complaints)
                    st.success("Loaded.")
                except DatasetError as error:
                    st.error(str(error))

        if has_data():
            st.success(st.session_state.get(SESSION_LABEL, "Dataset loaded"), icon=":material/database:")

        st.markdown("### 2 · Chart appearance")
        theme_name = st.radio(
            "Chart theme", ["Light", "Dark"], horizontal=True, label_visibility="collapsed",
            help="Charts are stepped for each surface separately, not simply inverted.",
        ).lower()

        st.markdown("---")
        st.caption(
            "Built with Pandas for cleaning, NumPy for the statistics and scoring, "
            "Matplotlib for the charts and Streamlit for this interface."
        )
    return theme_name


def _welcome() -> None:
    st.markdown("# 💧 CleanWater Access Tracker")
    st.markdown(
        "#### Turn a messy field register into a ranked list of where to send the tanker first."
    )
    st.markdown(
        '<p class="cw-caption">Built for NGO field officers and local councils monitoring '
        'drinking-water sources — contamination, shortages and pump breakdowns.</p>',
        unsafe_allow_html=True,
    )

    left, middle, right = st.columns(3)
    with left:
        st.markdown("**It cleans the data**")
        st.caption(
            "Mixed date formats, six spellings of *not working*, blank populations and duplicate "
            "rows are all repaired — and every repair is listed so nothing happens invisibly."
        )
    with middle:
        st.markdown("**It scores the urgency**")
        st.caption(
            "Each source is scored out of 100 from contamination, population exposed, inspection "
            "backlog, complaints and whether it physically works. Areas are ranked on a "
            "population-weighted mean."
        )
    with right:
        st.markdown("**It writes the brief**")
        st.caption(
            "A plain-text priority action report names the top locations, states the evidence and "
            "recommends the intervention — ready to paste into an email or a WhatsApp message."
        )

    st.markdown("---")
    st.info(
        "Load the sample dataset from the sidebar to explore 24 localities across Pakistan, "
        "or upload your own registry CSV.",
        icon=":material/arrow_back:",
    )
    if st.button("Load the sample dataset", type="primary"):
        load_sample_into_session()
        st.rerun()


def _filter_row(scored) -> Filters:
    """One filter row above everything it scopes."""
    st.markdown("##### Scope")
    columns = st.columns([1.1, 1.3, 1.3, 1.3, 1.0, 0.9])

    with columns[0]:
        provinces = st.multiselect("Province", options(scored, "province"), key="f_province")
    with columns[1]:
        district_pool = scored[scored["province"].isin(provinces)] if provinces else scored
        districts = st.multiselect("District", options(district_pool, "district"), key="f_district")
    with columns[2]:
        source_types = st.multiselect("Source type", options(scored, "source_type"), key="f_type")
    with columns[3]:
        quality = st.multiselect(
            "Water quality",
            [level for level in QUALITY_LEVELS if level in set(scored["water_quality_status"])],
            key="f_quality",
        )
    with columns[4]:
        max_population = int(scored["population_served"].max())
        min_population = st.number_input(
            "Min. population", min_value=0, max_value=max_population, value=0, step=100, key="f_pop"
        )
    with columns[5]:
        st.write("")
        only_overdue = st.toggle("Overdue only", key="f_overdue")

    return Filters(
        provinces=provinces,
        districts=districts,
        source_types=source_types,
        quality=quality,
        only_overdue=only_overdue,
        min_population=int(min_population),
    )


def main() -> None:
    """Entry point for ``streamlit run app.py``."""
    _configure_page()
    theme_name = _sidebar()
    theme = get_theme(theme_name)

    if not has_data():
        _welcome()
        return

    try:
        full = current_analysis()
    except DatasetError as error:
        st.error(str(error))
        return

    st.markdown("# 💧 CleanWater Access Tracker")
    reference = full.scored["reference_date"].iloc[0] if not full.is_empty else None
    if reference is not None:
        st.markdown(
            f'<p class="cw-caption">{len(full.scored):,} cleaned water sources · '
            f'{full.areas["area"].nunique():,} localities · assessed against '
            f'{reference:%d %b %Y}</p>',
            unsafe_allow_html=True,
        )

    filters = _filter_row(full.scored)
    analysis = full.subset(build_mask(full.scored, filters))

    if len(analysis.scored) != len(full.scored):
        st.caption(
            f"Showing {len(analysis.scored):,} of {len(full.scored):,} sources — {filters.describe()}"
        )

    tabs = st.tabs(
        ["Overview", "Action report", "Trends & backlog", "Source register", "Data quality", "Method"]
    )
    with tabs[0]:
        overview.render(analysis, theme)
    with tabs[1]:
        priority.render(analysis, theme)
    with tabs[2]:
        trends.render(analysis, theme)
    with tabs[3]:
        sources.render(analysis, theme)
    with tabs[4]:
        data_quality.render(analysis, theme)
    with tabs[5]:
        method.render(analysis, theme)
