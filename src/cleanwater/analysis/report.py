"""The Priority Action Report — a plain-text brief a field team can act on.

The report names the top locations by urgency and, for each, states the
evidence and a concrete recommended action. It is deliberately plain text
so it can be pasted into an email, a WhatsApp message or a situation
report without any formatting getting in the way.
"""

from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd

from ..config import (
    FUNC_BROKEN,
    INSPECTION_OVERDUE_DAYS,
    QUALITY_UNSAFE,
    REPORT_TOP_N,
)
from .statistics import Stat

WIDTH = 74
RULE = "=" * WIDTH
THIN = "-" * WIDTH


def recommend_actions(area_row: pd.Series, sources: pd.DataFrame) -> list[str]:
    """Derive concrete next steps for one area from its own evidence."""
    actions: list[str] = []

    unsafe = sources[sources["water_quality_status"] == QUALITY_UNSAFE]
    broken = sources[sources["functional_status"] == FUNC_BROKEN]
    overdue = sources[sources["days_effective"] > INSPECTION_OVERDUE_DAYS]

    # Confirmed contamination only. `people_at_risk` also counts untested
    # sources at a discount, so quoting it here would overstate the case a
    # field officer has to defend.
    on_unsafe = int(unsafe["population_served"].sum())
    if len(unsafe) > 0 and on_unsafe >= 1000:
        actions.append(
            f"Dispatch water tankers / emergency supply — {on_unsafe:,} people are "
            f"drinking from {len(unsafe)} confirmed contaminated source(s)."
        )
    elif len(unsafe) > 0:
        actions.append(
            f"Issue a boil-water advisory and arrange treatment for {len(unsafe)} "
            f"contaminated source(s) ({on_unsafe:,} people affected)."
        )

    if len(broken) > 0:
        pop = int(broken["population_served"].sum())
        actions.append(
            f"Send a repair crew — {len(broken)} source(s) are out of service, "
            f"cutting off about {pop:,} people."
        )

    if len(overdue) > 0:
        worst = int(overdue["days_effective"].max())
        actions.append(
            f"Schedule water-quality testing — {len(overdue)} source(s) are past the "
            f"{INSPECTION_OVERDUE_DAYS}-day inspection window, the worst by {worst:,} days."
        )

    if len(unsafe) > 0:
        contaminants = (
            unsafe["contaminant"].replace({"Not recorded": np.nan, "None detected": np.nan}).dropna()
        )
        if len(contaminants) > 0:
            named = ", ".join(contaminants.value_counts().index[:3])
            actions.append(f"Confirm treatment approach for the detected contaminants: {named}.")

    complaints = int(area_row["complaints"])
    if complaints >= 30:
        actions.append(
            f"Close the loop with the community — {complaints} complaints are on record for this area."
        )

    if not actions:
        actions.append("No urgent intervention indicated; keep on the routine monitoring cycle.")
    return actions


def _format_area_block(position: int, area_row: pd.Series, sources: pd.DataFrame) -> list[str]:
    lines: list[str] = []
    district = str(area_row.get("district") or "").strip()
    header = f"{position}. {area_row['area']}"
    if district:
        header += f", {district}"
    band = str(area_row["priority_band"]).upper()
    lines.append(f"{header}")
    lines.append(f"   URGENCY {area_row['area_score']:.0f}/100   [{band}]")

    worst_gap = int(area_row["max_days_since_inspection"])
    lines.append("   Evidence:")
    lines.append(f"     - People at risk      : {int(area_row['people_at_risk']):,}"
                 f" of {int(area_row['population_served']):,} served"
                 f"  (unsafe in full + untested at 55%)")
    lines.append(f"     - Unsafe sources      : {int(area_row['unsafe_sources'])}"
                 f" of {int(area_row['sources'])}")
    lines.append(f"     - Out of service      : {int(area_row['broken_sources'])}")
    lines.append(f"     - Longest gap since inspection : {worst_gap:,} days")
    lines.append(f"     - Complaints on record: {int(area_row['complaints'])}")
    lines.append(f"     - Main driver         : {area_row['top_driver']}")

    lines.append("   Recommended action:")
    for action in recommend_actions(area_row, sources):
        lines.append(f"     -> {action}")

    worst_sources = sources.sort_values("urgency_score", ascending=False).head(3)
    if not worst_sources.empty:
        lines.append("   Start with these sources:")
        for _, src in worst_sources.iterrows():
            gap = int(src["days_effective"])
            lines.append(
                f"     * {src['source_id']}  {src['source_type']} — "
                f"{src['water_quality_status']}, {src['functional_status']}, "
                f"{int(src['population_served']):,} served, last checked {gap:,}d ago "
                f"(score {src['urgency_score']:.0f})"
            )
    return lines


def build_priority_report(
    scored: pd.DataFrame,
    areas: pd.DataFrame,
    stats: list[Stat],
    top_n: int = REPORT_TOP_N,
    generated_at: datetime | None = None,
) -> str:
    """Render the full plain-text priority action report."""
    stamp = (generated_at or datetime.now()).strftime("%d %b %Y %H:%M")

    lines: list[str] = [RULE, "CLEANWATER ACCESS TRACKER — PRIORITY ACTION REPORT".center(WIDTH), RULE]

    if scored.empty or areas.empty:
        lines.append("")
        lines.append("No usable records in the current selection — nothing to prioritise.")
        lines.append(RULE)
        return "\n".join(lines)

    reference = pd.to_datetime(scored["reference_date"].iloc[0]).strftime("%d %b %Y")
    lines.append(f"Generated : {stamp}")
    lines.append(f"Data as of: {reference}")
    lines.append(
        f"Coverage  : {len(scored):,} water sources across {areas['area'].nunique():,} localities, "
        f"serving {int(scored['population_served'].sum()):,} people"
    )
    lines.append("")

    lines.append("SITUATION SUMMARY")
    lines.append(THIN)
    for stat in stats:
        lines.append(f"  {stat.label:<45} {stat.formatted():>18}")
    lines.append("")

    counts = areas["priority_band"].value_counts()
    band_summary = ", ".join(
        f"{counts.get(band, 0)} {band.lower()}" for band in ("Critical", "High", "Moderate", "Low")
    )
    lines.append(f"  Localities by band: {band_summary}")
    lines.append("")

    lines.append(f"TOP {min(top_n, len(areas))} LOCATIONS REQUIRING URGENT ATTENTION")
    lines.append(THIN)
    for position, (_, area_row) in enumerate(areas.head(top_n).iterrows(), start=1):
        block_sources = scored[scored["area"] == area_row["area"]]
        lines.extend(_format_area_block(position, area_row, block_sources))
        lines.append("")

    lines.append("HOW THE URGENCY SCORE IS BUILT")
    lines.append(THIN)
    lines.append("  Each source scores out of 100:")
    lines.append("    40 pts  water quality (Unsafe = full, Needs Inspection = 55%, Unknown = 45%)")
    lines.append("    25 pts  population exposed (served population x quality risk, log-scaled)")
    lines.append(f"    15 pts  time since last inspection (saturates at {2 * INSPECTION_OVERDUE_DAYS} days)")
    lines.append("    12 pts  complaints per 1,000 people served (capped at the 90th percentile)")
    lines.append("     8 pts  whether the source physically works")
    lines.append("  An area's score is the population-weighted mean of its sources, so a small")
    lines.append("  hamlet's failing pump cannot outrank a scheme serving thousands.")
    lines.append("")
    lines.append(RULE)
    lines.append("Prepared by CleanWater Access Tracker. Verify on the ground before dispatch.")
    lines.append(RULE)
    return "\n".join(lines)
