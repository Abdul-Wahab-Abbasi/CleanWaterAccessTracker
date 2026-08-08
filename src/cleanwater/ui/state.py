"""Data loading and filtering for the Streamlit layer.

Everything expensive is cached, and the filter state lives in one place so
a single filter row above the tabs scopes every chart identically.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import IO

import pandas as pd
import streamlit as st

from ..data.loader import (
    DatasetError,
    load_bundled_complaints,
    load_bundled_sources,
    read_complaints,
    read_sources,
)
from ..pipeline import Analysis, run_pipeline

SESSION_SOURCES = "raw_sources"
SESSION_COMPLAINTS = "raw_complaints"
SESSION_LABEL = "dataset_label"


@dataclass
class Filters:
    """The active scope. Applied once, to every view."""

    provinces: list[str] = field(default_factory=list)
    districts: list[str] = field(default_factory=list)
    source_types: list[str] = field(default_factory=list)
    quality: list[str] = field(default_factory=list)
    only_overdue: bool = False
    min_population: int = 0

    def describe(self) -> str:
        parts = []
        if self.provinces:
            parts.append(f"{len(self.provinces)} province(s)")
        if self.districts:
            parts.append(f"{len(self.districts)} district(s)")
        if self.source_types:
            parts.append(f"{len(self.source_types)} source type(s)")
        if self.quality:
            parts.append(", ".join(self.quality))
        if self.only_overdue:
            parts.append("overdue only")
        if self.min_population:
            parts.append(f"population ≥ {self.min_population:,}")
        return " · ".join(parts) if parts else "all records"


@st.cache_data(show_spinner=False)
def _analyse(raw_sources: pd.DataFrame, raw_complaints: pd.DataFrame) -> Analysis:
    return run_pipeline(raw_sources, raw_complaints)


def analyse(raw_sources: pd.DataFrame, raw_complaints: pd.DataFrame) -> Analysis:
    """Run (or reuse a cached run of) the full pipeline."""
    return _analyse(raw_sources, raw_complaints)


@st.cache_data(show_spinner=False)
def _bundled() -> tuple[pd.DataFrame, pd.DataFrame]:
    return load_bundled_sources(), load_bundled_complaints()


def load_sample_into_session() -> None:
    """Put the shipped sample dataset into the session."""
    sources, complaints = _bundled()
    st.session_state[SESSION_SOURCES] = sources
    st.session_state[SESSION_COMPLAINTS] = complaints
    st.session_state[SESSION_LABEL] = "Sample dataset — 24 localities, Pakistan"


def load_upload_into_session(sources_file: IO[bytes], complaints_file: IO[bytes] | None) -> None:
    """Put an uploaded registry (and optional complaints log) into the session.

    Raises :class:`~cleanwater.data.loader.DatasetError` if the registry
    cannot be read.
    """
    sources = read_sources(sources_file)
    complaints = (
        read_complaints(complaints_file)
        if complaints_file is not None
        else pd.DataFrame(columns=["source_id", "complaint_date"])
    )
    st.session_state[SESSION_SOURCES] = sources
    st.session_state[SESSION_COMPLAINTS] = complaints
    st.session_state[SESSION_LABEL] = getattr(sources_file, "name", "Uploaded dataset")


def has_data() -> bool:
    return SESSION_SOURCES in st.session_state


def current_analysis() -> Analysis:
    """The analysis for whatever dataset is currently loaded."""
    if not has_data():
        raise DatasetError("No dataset loaded.")
    return analyse(st.session_state[SESSION_SOURCES], st.session_state[SESSION_COMPLAINTS])


def build_mask(scored: pd.DataFrame, filters: Filters) -> pd.Series:
    """Turn the active filters into a boolean mask over the scored sources."""
    mask = pd.Series(True, index=scored.index)
    if filters.provinces:
        mask &= scored["province"].isin(filters.provinces)
    if filters.districts:
        mask &= scored["district"].isin(filters.districts)
    if filters.source_types:
        mask &= scored["source_type"].isin(filters.source_types)
    if filters.quality:
        mask &= scored["water_quality_status"].isin(filters.quality)
    if filters.only_overdue:
        from ..config import INSPECTION_OVERDUE_DAYS

        mask &= scored["days_effective"] > INSPECTION_OVERDUE_DAYS
    if filters.min_population:
        mask &= scored["population_served"] >= filters.min_population
    return mask


def options(scored: pd.DataFrame, column: str) -> list[str]:
    """Sorted unique values of a column, for a filter control."""
    if column not in scored.columns:
        return []
    return sorted(scored[column].dropna().astype(str).unique().tolist())
