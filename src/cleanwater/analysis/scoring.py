"""Urgency scoring — the decision logic behind the whole tool.

Each water source earns an urgency score out of 100, built from five
components with fixed maximum contributions (see
:data:`~cleanwater.config.SCORE_WEIGHTS`). The arithmetic is deliberately
transparent: every component is returned alongside the total so the app can
answer "why is this area top of the list?" rather than showing a black-box
number.

All numeric work here is NumPy so the model stays vectorised and the
weighting is visible in one place.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..config import (
    AREA_BANDS,
    FUNCTIONAL_RISK_FACTOR,
    INSPECTION_SATURATION_DAYS,
    PRIORITY_BANDS,
    QUALITY_RISK_FACTOR,
    QUALITY_UNSAFE,
    SCORE_WEIGHTS,
)

#: Days assumed since inspection when no date was ever recorded. A source
#: nobody can vouch for is treated as overdue, not as freshly checked.
UNKNOWN_INSPECTION_DAYS = float(INSPECTION_SATURATION_DAYS)

#: The five score components, in the order they are stacked everywhere.
COMPONENT_KEYS = ["quality", "population", "inspection", "complaints", "functionality"]
COMPONENT_COLUMNS = [f"score_{key}" for key in COMPONENT_KEYS]
COMPONENT_LABELS = [
    "Water quality",
    "Population exposed",
    "Overdue inspection",
    "Complaints",
    "Breakdown",
]


def _log_minmax(values: np.ndarray) -> np.ndarray:
    """Scale a right-skewed positive quantity to 0-1 on a log scale.

    Populations served run from a few dozen to tens of thousands; a plain
    min-max would let one mega-scheme flatten everything else.
    """
    logged = np.log1p(np.clip(values, 0, None))
    low, high = logged.min(), logged.max()
    if not np.isfinite(low) or high - low < 1e-9:
        return np.zeros_like(logged)
    return (logged - low) / (high - low)


def _capped_ratio(values: np.ndarray, cap: float) -> np.ndarray:
    """Scale to 0-1 against a cap, so outliers do not dominate."""
    if not np.isfinite(cap) or cap <= 0:
        return np.zeros_like(values, dtype=float)
    return np.clip(values / cap, 0.0, 1.0)


def priority_band(score: float) -> str:
    """Name the urgency band an individual source's score falls into."""
    for name, floor in PRIORITY_BANDS:
        if score >= floor:
            return name
    return PRIORITY_BANDS[-1][0]


def area_band(score: float) -> str:
    """Name the urgency band a locality's (averaged) score falls into."""
    for name, floor in AREA_BANDS:
        if score >= floor:
            return name
    return AREA_BANDS[-1][0]


def score_sources(clean: pd.DataFrame) -> pd.DataFrame:
    """Add urgency scores and their components to a cleaned registry.

    Returns a copy with these extra columns:

    ``quality_risk``            share of the served population exposed
    ``people_at_risk``          ``population_served * quality_risk``
    ``score_quality`` ...       the five weighted components
    ``urgency_score``           0-100 total
    ``priority_band``           Critical / High / Moderate / Low
    ``top_driver``              the component contributing the most points
    """
    frame = clean.copy()
    if frame.empty:
        for column in (
            "quality_risk", "people_at_risk", "score_quality", "score_population",
            "score_inspection", "score_complaints", "score_functionality",
            "urgency_score", "days_effective",
        ):
            frame[column] = pd.Series(dtype=float)
        frame["priority_band"] = pd.Series(dtype="string")
        frame["top_driver"] = pd.Series(dtype="string")
        return frame

    population = frame["population_served"].to_numpy(dtype=float)
    complaints = frame["complaint_count"].to_numpy(dtype=float)

    days = frame["days_since_inspection"].to_numpy(dtype=float)
    days = np.where(np.isnan(days), UNKNOWN_INSPECTION_DAYS, days)
    frame["days_effective"] = days

    quality_risk = frame["water_quality_status"].map(QUALITY_RISK_FACTOR).fillna(0.45).to_numpy(dtype=float)
    functional_risk = (
        frame["functional_status"].map(FUNCTIONAL_RISK_FACTOR).fillna(0.35).to_numpy(dtype=float)
    )

    # -- Component 1: water quality ----------------------------------------
    score_quality = SCORE_WEIGHTS["quality"] * quality_risk

    # -- Component 2: population exposed -----------------------------------
    # Exposure, not headcount: 5,000 people on a safe tap is not a priority.
    people_at_risk = population * quality_risk
    score_population = SCORE_WEIGHTS["population"] * _log_minmax(people_at_risk)

    # -- Component 3: inspection recency -----------------------------------
    score_inspection = SCORE_WEIGHTS["inspection"] * _capped_ratio(days, INSPECTION_SATURATION_DAYS)

    # -- Component 4: complaint pressure -----------------------------------
    # Per 1,000 people served, so a small hamlet's 8 complaints are not
    # buried by a large scheme's 12.
    complaint_rate = complaints / np.maximum(population, 1.0) * 1000.0
    cap = float(np.percentile(complaint_rate, 90)) if complaint_rate.size else 0.0
    score_complaints = SCORE_WEIGHTS["complaints"] * _capped_ratio(complaint_rate, cap)

    # -- Component 5: whether it physically works --------------------------
    score_functionality = SCORE_WEIGHTS["functionality"] * functional_risk

    components = np.vstack(
        [score_quality, score_population, score_inspection, score_complaints, score_functionality]
    )
    total = components.sum(axis=0)

    frame["quality_risk"] = quality_risk
    frame["people_at_risk"] = np.rint(people_at_risk).astype(int)
    frame["complaint_rate_per_1k"] = np.round(complaint_rate, 2)
    frame["score_quality"] = np.round(score_quality, 2)
    frame["score_population"] = np.round(score_population, 2)
    frame["score_inspection"] = np.round(score_inspection, 2)
    frame["score_complaints"] = np.round(score_complaints, 2)
    frame["score_functionality"] = np.round(score_functionality, 2)
    frame["urgency_score"] = np.round(np.clip(total, 0, 100), 1)
    frame["priority_band"] = [priority_band(value) for value in frame["urgency_score"]]

    # The "driver" is the component closest to maxing out its own budget,
    # not the one worth the most raw points -- otherwise water quality, the
    # heaviest component, would be named for almost every source and the
    # field would tell a user nothing.
    caps = np.array([SCORE_WEIGHTS[key] for key in COMPONENT_KEYS], dtype=float).reshape(-1, 1)
    saturation = components / caps
    frame["top_driver"] = np.array(COMPONENT_LABELS)[saturation.argmax(axis=0)]
    return frame


def rank_areas(scored: pd.DataFrame) -> pd.DataFrame:
    """Roll source-level scores up to an area-level priority list.

    The area score is the **population-weighted** mean of its sources, so a
    contaminated hand pump serving 40 people cannot outrank a failing
    scheme serving 4,000.
    """
    if scored.empty:
        return pd.DataFrame(
            columns=[
                "area", "district", "province", "sources", "population_served",
                "people_at_risk", "unsafe_sources", "broken_sources", "complaints",
                "max_days_since_inspection", "area_score", "priority_band", "top_driver",
            ]
        )

    rows = []
    for area, group in scored.groupby("area", sort=False):
        weights = group["population_served"].to_numpy(dtype=float)
        scores = group["urgency_score"].to_numpy(dtype=float)
        weighted = float(np.average(scores, weights=weights)) if weights.sum() > 0 else float(scores.mean())

        # Population-weighted mean of each component, so an area's score can
        # be broken back down into the reasons that produced it.
        component_means = {
            column: round(
                float(np.average(group[column].to_numpy(dtype=float), weights=weights))
                if weights.sum() > 0
                else float(group[column].mean()),
                2,
            )
            for column in COMPONENT_COLUMNS
        }
        caps = np.array([SCORE_WEIGHTS[key] for key in COMPONENT_KEYS], dtype=float)
        saturation = np.array([component_means[column] for column in COMPONENT_COLUMNS]) / caps

        rows.append(
            {
                **component_means,
                "area": area,
                "district": group["district"].mode().iat[0] if group["district"].notna().any() else "",
                "province": group["province"].mode().iat[0] if group["province"].notna().any() else "",
                "sources": int(len(group)),
                "population_served": int(group["population_served"].sum()),
                "people_at_risk": int(group["people_at_risk"].sum()),
                "unsafe_sources": int((group["water_quality_status"] == QUALITY_UNSAFE).sum()),
                "broken_sources": int((group["functional_status"] == "Broken").sum()),
                "complaints": int(group["complaint_count"].sum()),
                "max_days_since_inspection": int(np.nanmax(group["days_effective"].to_numpy(dtype=float))),
                "area_score": round(weighted, 1),
                "top_driver": COMPONENT_LABELS[int(saturation.argmax())],
                "latitude": float(group["latitude"].mean()) if group["latitude"].notna().any() else np.nan,
                "longitude": float(group["longitude"].mean()) if group["longitude"].notna().any() else np.nan,
            }
        )

    areas = pd.DataFrame(rows)
    areas["priority_band"] = [area_band(value) for value in areas["area_score"]]
    areas = areas.sort_values(["area_score", "people_at_risk"], ascending=False).reset_index(drop=True)
    areas.insert(0, "rank", np.arange(1, len(areas) + 1))
    return areas
