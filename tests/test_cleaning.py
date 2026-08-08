"""Tests for the Pandas cleaning pipeline."""

from __future__ import annotations

from datetime import datetime

import pandas as pd
import pytest

from cleanwater.data.cleaning import clean_sources
from cleanwater.data.loader import DatasetError, normalise_headers, read_sources

TODAY = datetime(2026, 8, 1)


def make_raw(**overrides) -> pd.DataFrame:
    base = {
        "source_id": ["PK-1", "PK-2", "PK-3"],
        "area": ["Mithi", "  MITHI ", "Islamkot"],
        "district": ["Tharparkar"] * 3,
        "province": ["Sindh"] * 3,
        "source_type": ["hand pump", "HP", "RO Plant"],
        "water_quality_status": ["un-safe", "Potable", "pending test"],
        "contaminant": ["Arsenic", "None", None],
        "functional_status": ["Out of Order", "working", "Low Flow"],
        "last_inspection_date": ["2025-03-14", "14/03/2025", "14-Mar-2025"],
        "population_served": ["1,200", "", "800"],
        "complaint_count": ["12", "-1", ""],
        "latitude": ["24.74", "24.75", "24.70"],
        "longitude": ["69.80", "69.81", "70.18"],
    }
    base.update(overrides)
    return pd.DataFrame(base)


def test_locality_casing_is_unified():
    clean, _ = clean_sources(make_raw(), today=TODAY)
    assert set(clean["area"]) == {"Mithi", "Islamkot"}


def test_quality_synonyms_collapse_to_the_controlled_vocabulary():
    clean, _ = clean_sources(make_raw(), today=TODAY)
    assert sorted(clean["water_quality_status"]) == ["Needs Inspection", "Safe", "Unsafe"]


def test_all_three_date_layouts_parse_to_the_same_day():
    clean, _ = clean_sources(make_raw(), today=TODAY)
    parsed = clean["last_inspection_date"].dropna()
    assert len(parsed) == 3
    assert set(parsed.dt.strftime("%Y-%m-%d")) == {"2025-03-14"}


def test_blank_population_is_imputed_not_zeroed():
    clean, report = clean_sources(make_raw(), today=TODAY)
    assert (clean["population_served"] > 0).all()
    assert clean["population_imputed"].sum() == 1
    assert any("population" in step.action.lower() for step in report.steps)


def test_negative_and_blank_complaints_become_zero():
    clean, _ = clean_sources(make_raw(), today=TODAY)
    assert (clean["complaint_count"] >= 0).all()
    assert int(clean["complaint_count"].sum()) == 12


def test_missing_dates_are_flagged_not_dropped():
    raw = make_raw(last_inspection_date=["2025-03-14", "", None])
    clean, _ = clean_sources(raw, today=TODAY)
    assert len(clean) == 3
    assert int(clean["inspection_date_missing"].sum()) == 2


def test_future_dates_are_cleared():
    raw = make_raw(last_inspection_date=["2030-01-01", "14/03/2025", "14-Mar-2025"])
    clean, report = clean_sources(raw, today=TODAY)
    assert int(clean["inspection_date_missing"].sum()) == 1
    assert any("future" in step.action.lower() for step in report.steps)


def test_rows_without_a_locality_are_dropped():
    raw = make_raw(area=["Mithi", "   ", "Islamkot"])
    clean, report = clean_sources(raw, today=TODAY)
    assert len(clean) == 2
    assert report.rows_dropped == 1


def test_duplicate_ids_keep_the_most_recent_inspection():
    raw = make_raw(
        source_id=["PK-1", "PK-1", "PK-3"],
        last_inspection_date=["2024-01-01", "2026-01-01", "14-Mar-2025"],
    )
    clean, _ = clean_sources(raw, today=TODAY)
    kept = clean[clean["source_id"] == "PK-1"]
    assert len(kept) == 1
    assert kept["last_inspection_date"].iloc[0].year == 2026


def test_absent_optional_columns_are_created():
    raw = make_raw().drop(columns=["contaminant", "latitude", "longitude"])
    clean, _ = clean_sources(raw, today=TODAY)
    for column in ("contaminant", "latitude", "longitude"):
        assert column in clean.columns


def test_header_aliases_are_recognised():
    raw = pd.DataFrame({"Locality": ["Mithi"], "Water Quality": ["Safe"], "Population": ["100"]})
    renamed = normalise_headers(raw)
    assert list(renamed.columns) == ["area", "water_quality_status", "population_served"]


def test_missing_required_columns_raise(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("foo,bar\n1,2\n", encoding="utf-8")
    with pytest.raises(DatasetError, match="missing required column"):
        read_sources(path)
