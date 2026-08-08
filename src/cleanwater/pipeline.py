"""One call that turns a raw CSV into everything the app needs.

Keeping the orchestration here means the Streamlit layer never has to know
the order of the steps, and the same pipeline can be driven from a script,
a test or a notebook.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import pandas as pd

from .analysis.report import build_priority_report
from .analysis.scoring import rank_areas, score_sources
from .analysis.statistics import Stat, compute_statistics, monthly_complaint_trend
from .config import REPORT_TOP_N
from .data.cleaning import CleaningReport, clean_sources


@dataclass
class Analysis:
    """The full result set for one dataset (or one filtered slice of it)."""

    raw: pd.DataFrame
    clean: pd.DataFrame
    scored: pd.DataFrame
    areas: pd.DataFrame
    stats: list[Stat]
    complaints: pd.DataFrame
    trend: pd.DataFrame
    cleaning_report: CleaningReport

    @property
    def is_empty(self) -> bool:
        return self.scored.empty

    def report_text(self, top_n: int = REPORT_TOP_N) -> str:
        """Render the plain-text priority action report for this slice."""
        return build_priority_report(self.scored, self.areas, self.stats, top_n=top_n)

    def subset(self, mask: pd.Series) -> "Analysis":
        """Re-derive every rollup for a filtered slice of the sources.

        Scores are *not* recomputed — an area's urgency must not change just
        because a user narrowed the view — but the area ranking, statistics
        and complaint trend are all rebuilt from the remaining rows.
        """
        scored = self.scored[mask].copy()
        complaints = self.complaints
        if not complaints.empty and "source_id" in complaints.columns:
            complaints = complaints[complaints["source_id"].isin(scored["source_id"])].copy()
        return Analysis(
            raw=self.raw,
            clean=self.clean,
            scored=scored,
            areas=rank_areas(scored),
            stats=compute_statistics(scored),
            complaints=complaints,
            trend=monthly_complaint_trend(complaints),
            cleaning_report=self.cleaning_report,
        )


def run_pipeline(
    raw_sources: pd.DataFrame,
    raw_complaints: pd.DataFrame | None = None,
    today: datetime | None = None,
) -> Analysis:
    """Clean, score, rank and summarise a raw water-source registry."""
    clean, report = clean_sources(raw_sources, today=today)
    scored = score_sources(clean)
    areas = rank_areas(scored)
    stats = compute_statistics(scored)

    complaints = raw_complaints if raw_complaints is not None else pd.DataFrame()
    trend = monthly_complaint_trend(complaints)

    return Analysis(
        raw=raw_sources,
        clean=clean,
        scored=scored,
        areas=areas,
        stats=stats,
        complaints=complaints,
        trend=trend,
        cleaning_report=report,
    )
