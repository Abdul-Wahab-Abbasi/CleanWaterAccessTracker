"""Small reusable Streamlit pieces: stat tiles, chart cards, table twins."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from matplotlib.figure import Figure

from ..analysis.statistics import Stat

#: Colours used for the priority badge in the UI chrome (not in charts).
BAND_BADGE = {
    "Critical": ("#d03b3b", "#ffffff"),
    "High": ("#ec835a", "#1a1a19"),
    "Moderate": ("#fab219", "#1a1a19"),
    "Low": ("#0ca30c", "#ffffff"),
}


def page_style() -> None:
    """Inject the small amount of CSS the layout needs."""
    st.markdown(
        """
        <style>
          .block-container { padding-top: 2.2rem; max-width: 1280px; }
          .cw-badge {
              display:inline-block; padding:2px 10px; border-radius:999px;
              font-size:0.74rem; font-weight:700; letter-spacing:0.04em;
              text-transform:uppercase; vertical-align:middle;
          }
          .cw-caption { color:#6b6a66; font-size:0.86rem; line-height:1.5; }
          .cw-rule { border:0; border-top:1px solid rgba(128,128,128,0.22); margin:1.1rem 0 1.3rem; }
          div[data-testid="stMetricValue"] { font-size:1.65rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def badge(band: str) -> str:
    """An inline HTML priority badge."""
    background, ink = BAND_BADGE.get(band, ("#898781", "#ffffff"))
    return (
        f'<span class="cw-badge" style="background:{background};color:{ink};">{band}</span>'
    )


def stat_tiles(stats: list[Stat], keys: list[str], columns: int = 4) -> None:
    """Render selected statistics as a row of tiles.

    The number *is* the chart here — no plot is drawn for a single figure.
    """
    lookup = {stat.key: stat for stat in stats}
    chosen = [lookup[key] for key in keys if key in lookup]
    if not chosen:
        return
    for start in range(0, len(chosen), columns):
        row = chosen[start : start + columns]
        for column, stat in zip(st.columns(len(row)), row):
            with column:
                st.metric(stat.label, stat.formatted(), help=stat.question)


def chart_card(
    title: str,
    figure: Figure,
    reading: str,
    table: pd.DataFrame | None = None,
    table_label: str = "View the numbers behind this chart",
) -> None:
    """A chart with its plain-English reading and an optional table twin.

    Every chart gets a table twin so no value is reachable by colour alone.
    """
    st.markdown(f"#### {title}")
    st.markdown(f'<p class="cw-caption">{reading}</p>', unsafe_allow_html=True)
    st.pyplot(figure, use_container_width=True)
    if table is not None and not table.empty:
        with st.expander(table_label):
            st.dataframe(table, use_container_width=True, hide_index=True)


def section(title: str, subtitle: str = "") -> None:
    st.markdown('<hr class="cw-rule">', unsafe_allow_html=True)
    st.markdown(f"### {title}")
    if subtitle:
        st.markdown(f'<p class="cw-caption">{subtitle}</p>', unsafe_allow_html=True)


def empty_state(message: str) -> None:
    st.info(message, icon=":material/filter_alt_off:")

