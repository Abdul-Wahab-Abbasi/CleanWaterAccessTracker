"""Tests for the NumPy urgency model and the area rollup."""

from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from cleanwater.analysis.scoring import area_band, priority_band, rank_areas, score_sources
from cleanwater.analysis.statistics import compute_statistics, monthly_complaint_trend
from cleanwater.config import INSPECTION_OVERDUE_DAYS, SCORE_WEIGHTS
from cleanwater.data.cleaning import clean_sources

TODAY = datetime(2026, 8, 1)


def build(rows: list[dict]) -> pd.DataFrame:
    """Clean and score a small hand-written registry."""
    raw = pd.DataFrame(rows)
    clean, _ = clean_sources(raw, today=TODAY)
    return score_sources(clean)


def row(**overrides) -> dict:
    base = {
        "source_id": "PK-1",
        "area": "Alpha",
        "district": "D",
        "province": "P",
        "source_type": "Hand Pump",
        "water_quality_status": "Safe",
        "contaminant": "None",
        "functional_status": "Working",
        "last_inspection_date": "2026-07-01",
        "population_served": "1000",
        "complaint_count": "0",
        "latitude": "24.0",
        "longitude": "68.0",
    }
    base.update(overrides)
    return base


def test_weights_sum_to_one_hundred():
    assert sum(SCORE_WEIGHTS.values()) == 100


def test_a_recent_safe_working_source_scores_near_zero():
    scored = build([row()])
    assert scored["urgency_score"].iloc[0] < 5


def test_an_unsafe_broken_never_inspected_source_scores_high():
    scored = build(
        [
            row(source_id="PK-1"),
            row(
                source_id="PK-2", water_quality_status="Contaminated",
                functional_status="Out of Order", last_inspection_date="",
                population_served="5000", complaint_count="80",
            ),
        ]
    )
    worst = scored[scored["source_id"] == "PK-2"].iloc[0]
    assert worst["urgency_score"] > 70
    assert worst["priority_band"] == "Critical"


def test_scores_stay_inside_zero_to_one_hundred():
    scored = build(
        [
            row(source_id=f"PK-{i}", water_quality_status=q, functional_status=f,
                population_served=str(p), complaint_count=str(c))
            for i, (q, f, p, c) in enumerate(
                [("Safe", "Working", 10, 0), ("Unsafe", "Broken", 90000, 500),
                 ("Pending", "Low Flow", 500, 20), ("N/A", "Unknown", 2000, 3)],
                start=1,
            )
        ]
    )
    assert scored["urgency_score"].between(0, 100).all()


def test_people_at_risk_is_zero_for_safe_water():
    scored = build([row(), row(source_id="PK-2", water_quality_status="Unsafe")])
    safe = scored[scored["source_id"] == "PK-1"].iloc[0]
    unsafe = scored[scored["source_id"] == "PK-2"].iloc[0]
    assert safe["people_at_risk"] == 0
    assert unsafe["people_at_risk"] == unsafe["population_served"]


def test_missing_inspection_date_is_treated_as_worst_case():
    scored = build([row(last_inspection_date=""), row(source_id="PK-2")])
    never = scored[scored["source_id"] == "PK-1"].iloc[0]
    assert never["days_effective"] == 2 * INSPECTION_OVERDUE_DAYS
    assert never["score_inspection"] == pytest.approx(SCORE_WEIGHTS["inspection"])


def test_area_score_is_population_weighted():
    """A failing pump serving 40 must not outrank a failing scheme serving 4,000."""
    scored = build(
        [
            # Alpha: one tiny disaster, everything else fine.
            row(source_id="A1", area="Alpha", water_quality_status="Unsafe",
                functional_status="Broken", population_served="40", last_inspection_date=""),
            row(source_id="A2", area="Alpha", population_served="4000"),
            # Beta: the big scheme itself is the disaster.
            row(source_id="B1", area="Beta", water_quality_status="Unsafe",
                functional_status="Broken", population_served="4000", last_inspection_date=""),
            row(source_id="B2", area="Beta", population_served="40"),
        ]
    )
    areas = rank_areas(scored).set_index("area")
    assert areas.loc["Beta", "area_score"] > areas.loc["Alpha", "area_score"]
    assert areas.loc["Beta", "rank"] == 1


def test_area_components_sum_to_the_area_score():
    scored = build([row(source_id=f"PK-{i}", population_served=str(500 * i)) for i in range(1, 5)])
    areas = rank_areas(scored)
    total = areas[
        ["score_quality", "score_population", "score_inspection",
         "score_complaints", "score_functionality"]
    ].sum(axis=1)
    assert np.allclose(total, areas["area_score"], atol=0.05)


def test_complaints_are_normalised_per_thousand_people():
    """A hamlet's 10 complaints must outweigh a city scheme's 12."""
    scored = build(
        [
            row(source_id="SMALL", population_served="200", complaint_count="10",
                water_quality_status="Unsafe"),
            row(source_id="BIG", population_served="20000", complaint_count="12",
                water_quality_status="Unsafe"),
        ]
    )
    small = scored[scored["source_id"] == "SMALL"].iloc[0]
    big = scored[scored["source_id"] == "BIG"].iloc[0]
    assert small["score_complaints"] > big["score_complaints"]


def test_bands_use_different_thresholds_for_sources_and_areas():
    assert priority_band(65) == "High"
    assert area_band(65) == "Critical"
    assert priority_band(0) == "Low"
    assert area_band(0) == "Low"


def test_empty_input_is_handled():
    empty = score_sources(pd.DataFrame(columns=["area"]))
    assert empty.empty
    assert rank_areas(empty).empty
    assert compute_statistics(empty) == []


def test_statistics_answer_their_questions():
    scored = build(
        [
            row(source_id="PK-1", water_quality_status="Unsafe", population_served="1000"),
            row(source_id="PK-2", water_quality_status="Unsafe", population_served="3000"),
            row(source_id="PK-3", water_quality_status="Safe", population_served="500"),
        ]
    )
    stats = {stat.key: stat.value for stat in compute_statistics(scored)}
    assert stats["avg_population_per_unsafe_source"] == pytest.approx(2000)
    assert stats["people_on_unsafe_water"] == pytest.approx(4000)
    assert stats["pct_overdue_inspection"] == pytest.approx(0.0)


def test_monthly_trend_buckets_and_smooths():
    log = pd.DataFrame(
        {
            "source_id": ["PK-1"] * 5,
            "complaint_date": pd.to_datetime(
                ["2026-01-04", "2026-01-19", "2026-02-02", "2026-03-11", "2026-03-28"]
            ),
        }
    )
    trend = monthly_complaint_trend(log)
    assert list(trend["complaints"]) == [2, 1, 2]
    assert trend["rolling_3m"].iloc[-1] == pytest.approx(5 / 3)


def test_monthly_trend_survives_an_empty_log():
    assert monthly_complaint_trend(pd.DataFrame()).empty
