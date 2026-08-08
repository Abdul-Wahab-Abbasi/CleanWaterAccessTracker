"""NumPy statistics that answer questions a programme manager actually asks.

Every figure here is computed with NumPy over arrays pulled out of the
cleaned frame, and every one is returned with the plain-English question it
answers, so the UI can show the number and its meaning together.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..config import (
    FUNC_BROKEN,
    INSPECTION_OVERDUE_DAYS,
    QUALITY_NEEDS_INSPECTION,
    QUALITY_UNSAFE,
)


@dataclass
class Stat:
    """A single headline figure with the question it answers."""

    key: str
    label: str
    value: float
    unit: str = ""
    question: str = ""

    def formatted(self) -> str:
        if not np.isfinite(self.value):
            return "n/a"
        if self.unit == "%":
            return f"{self.value:.1f}%"
        if self.unit == "people":
            return f"{self.value:,.0f}"
        if self.unit == "days":
            return f"{self.value:,.0f} days"
        if self.unit == "score":
            return f"{self.value:.1f}/100"
        if abs(self.value - round(self.value)) < 1e-9:
            return f"{self.value:,.0f}"
        return f"{self.value:,.2f}"


def _safe(func, values: np.ndarray, default: float = float("nan")) -> float:
    """Apply a NumPy reduction, returning ``default`` for empty input."""
    if values.size == 0:
        return default
    result = float(func(values))
    return result if np.isfinite(result) else default


def compute_statistics(scored: pd.DataFrame) -> list[Stat]:
    """Compute the headline statistics over a scored registry."""
    if scored.empty:
        return []

    population = scored["population_served"].to_numpy(dtype=float)
    complaints = scored["complaint_count"].to_numpy(dtype=float)
    days = scored["days_effective"].to_numpy(dtype=float)
    scores = scored["urgency_score"].to_numpy(dtype=float)
    quality = scored["water_quality_status"].to_numpy()
    functional = scored["functional_status"].to_numpy()

    unsafe_mask = quality == QUALITY_UNSAFE
    untested_mask = quality == QUALITY_NEEDS_INSPECTION
    overdue_mask = days > INSPECTION_OVERDUE_DAYS
    broken_mask = functional == FUNC_BROKEN

    stats: list[Stat] = [
        Stat(
            key="avg_population_per_unsafe_source",
            label="Average population per contaminated source",
            value=_safe(np.mean, population[unsafe_mask], 0.0),
            unit="people",
            question="If one unsafe source is fixed, how many people does it typically serve?",
        ),
        Stat(
            key="pct_overdue_inspection",
            label="Sources overdue for inspection",
            value=float(np.mean(overdue_mask) * 100.0),
            unit="%",
            question=f"What share has gone more than {INSPECTION_OVERDUE_DAYS} days without a check?",
        ),
        Stat(
            key="people_on_unsafe_water",
            label="People drinking from unsafe sources",
            value=_safe(np.sum, population[unsafe_mask], 0.0),
            unit="people",
            question="How large is the population currently exposed to contamination?",
        ),
        Stat(
            key="people_on_untested_water",
            label="People on untested sources",
            value=_safe(np.sum, population[untested_mask], 0.0),
            unit="people",
            question="How many are relying on water whose quality nobody has confirmed?",
        ),
        Stat(
            key="median_days_since_inspection",
            label="Median time since last inspection",
            value=_safe(np.median, days, 0.0),
            unit="days",
            question="How stale is the typical inspection record?",
        ),
        Stat(
            key="p90_days_since_inspection",
            label="Worst decile inspection gap",
            value=_safe(lambda a: np.percentile(a, 90), days, 0.0),
            unit="days",
            question="How long have the most neglected 10% of sources gone unchecked?",
        ),
        Stat(
            key="pct_broken",
            label="Sources not working at all",
            value=float(np.mean(broken_mask) * 100.0),
            unit="%",
            question="What share of infrastructure is out of service and needs repair?",
        ),
        Stat(
            key="weighted_mean_urgency",
            label="Population-weighted urgency",
            value=(
                float(np.average(scores, weights=population))
                if population.sum() > 0
                else _safe(np.mean, scores, 0.0)
            ),
            unit="score",
            question="Weighting every source by the people it serves, how urgent is the network overall?",
        ),
        Stat(
            key="total_complaints",
            label="Complaints on record",
            value=_safe(np.sum, complaints, 0.0),
            question="How much community pressure is in the system?",
        ),
        Stat(
            key="complaint_inspection_correlation",
            label="Complaints vs. inspection gap (correlation)",
            value=_correlation(days, complaints),
            question="Do the least-inspected sources also generate the most complaints?",
        ),
    ]
    return stats


def _correlation(left: np.ndarray, right: np.ndarray) -> float:
    """Pearson correlation, guarding against a zero-variance array."""
    if left.size < 3 or np.std(left) == 0 or np.std(right) == 0:
        return float("nan")
    return float(np.corrcoef(left, right)[0, 1])


def monthly_complaint_trend(complaints: pd.DataFrame) -> pd.DataFrame:
    """Aggregate a dated complaints log into a monthly series.

    Returns columns ``month`` (period start), ``complaints`` and
    ``rolling_3m`` (a 3-month rolling mean that smooths monsoon spikes).
    """
    empty = pd.DataFrame(columns=["month", "complaints", "rolling_3m"])
    if complaints is None or complaints.empty or "complaint_date" not in complaints.columns:
        return empty

    dated = complaints.dropna(subset=["complaint_date"]).copy()
    if dated.empty:
        return empty

    dated["month"] = dated["complaint_date"].dt.to_period("M").dt.to_timestamp()
    series = dated.groupby("month").size().rename("complaints").reset_index()
    series = series.sort_values("month").reset_index(drop=True)
    series["rolling_3m"] = series["complaints"].rolling(window=3, min_periods=1).mean()
    return series
