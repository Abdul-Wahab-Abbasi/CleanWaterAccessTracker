"""End-to-end tests over the shipped sample data, plus chart smoke tests."""

from __future__ import annotations

import matplotlib
import pandas as pd
import pytest

matplotlib.use("Agg")

from cleanwater import run_pipeline  # noqa: E402
from cleanwater.data.loader import load_bundled_complaints, load_bundled_sources  # noqa: E402
from cleanwater.viz import (  # noqa: E402
    area_urgency_ranking,
    complaint_trend,
    coverage_curve,
    inspection_recency,
    population_at_risk_by_type,
    score_breakdown,
    status_distribution,
)
from cleanwater.viz.theme import DARK, LIGHT  # noqa: E402


@pytest.fixture(scope="module")
def analysis():
    return run_pipeline(load_bundled_sources(), load_bundled_complaints())


def test_sample_data_cleans_and_scores(analysis):
    assert analysis.cleaning_report.rows_in > 300
    assert analysis.cleaning_report.rows_out < analysis.cleaning_report.rows_in
    assert analysis.cleaning_report.total_fixes > 0
    assert not analysis.scored.empty
    assert analysis.scored["urgency_score"].between(0, 100).all()


def test_areas_are_ranked_and_banded(analysis):
    areas = analysis.areas
    assert list(areas["rank"]) == sorted(areas["rank"])
    assert areas["area_score"].is_monotonic_decreasing
    assert set(areas["priority_band"]) <= {"Critical", "High", "Moderate", "Low"}


def test_report_names_the_top_locations(analysis):
    report = analysis.report_text(top_n=5)
    assert "PRIORITY ACTION REPORT" in report
    for area in analysis.areas.head(5)["area"]:
        assert area in report
    assert "Recommended action:" in report


def test_report_survives_an_empty_selection(analysis):
    empty = analysis.subset(pd.Series(False, index=analysis.scored.index))
    assert empty.is_empty
    assert "nothing to prioritise" in empty.report_text()


def test_subset_rebuilds_rollups_without_rescoring(analysis):
    mask = analysis.scored["province"] == "Sindh"
    slice_ = analysis.subset(mask)
    assert len(slice_.scored) == int(mask.sum())
    assert set(slice_.areas["area"]) == set(analysis.scored.loc[mask, "area"])
    # Scores are a property of the source, not of the current view.
    merged = slice_.scored.merge(analysis.scored, on="source_id", suffixes=("_a", "_b"))
    assert (merged["urgency_score_a"] == merged["urgency_score_b"]).all()


def test_complaint_trend_covers_two_years(analysis):
    assert len(analysis.trend) >= 12
    assert analysis.trend["complaints"].sum() > 0


@pytest.mark.parametrize("theme", [LIGHT, DARK], ids=["light", "dark"])
def test_every_chart_renders_in_both_themes(analysis, theme):
    figures = [
        area_urgency_ranking(analysis.areas, theme),
        complaint_trend(analysis.trend, theme),
        status_distribution(analysis.scored, theme),
        population_at_risk_by_type(analysis.scored, theme),
        inspection_recency(analysis.scored, theme),
        coverage_curve(analysis.scored, theme),
        score_breakdown(analysis.areas.iloc[0], theme),
    ]
    for figure in figures:
        assert figure.get_axes()
        assert figure.get_facecolor() is not None


@pytest.mark.parametrize("theme", [LIGHT, DARK], ids=["light", "dark"])
def test_charts_handle_empty_input(theme):
    empty = pd.DataFrame(
        columns=[
            "area", "source_type", "water_quality_status", "population_served",
            "people_at_risk", "days_effective", "complaint_rate_per_1k", "urgency_score",
        ]
    )
    assert area_urgency_ranking(empty, theme).get_axes()
    assert complaint_trend(pd.DataFrame(), theme).get_axes()
    assert status_distribution(empty, theme).get_axes()
    assert inspection_recency(empty, theme).get_axes()
