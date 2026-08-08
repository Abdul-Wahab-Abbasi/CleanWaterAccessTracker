"""Pandas cleaning pipeline for messy field registries.

Field data arrives with blank cells, six spellings of "not working", four
date layouts and the odd duplicate row. Every fix applied here is recorded
in a :class:`CleaningReport` so the app can show a user exactly what was
changed -- an NGO analyst should never have to trust an invisible cleanup.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

import pandas as pd

from ..config import (
    CANONICAL_COLUMNS,
    DATE_FORMATS,
    FUNC_UNKNOWN,
    FUNCTIONAL_SYNONYMS,
    QUALITY_SYNONYMS,
    QUALITY_UNKNOWN,
    SOURCE_TYPE_SYNONYMS,
)


@dataclass
class CleaningStep:
    """One recorded repair: what was done, and to how many rows."""

    action: str
    rows_affected: int
    detail: str = ""


@dataclass
class CleaningReport:
    """Audit trail for a cleaning run."""

    rows_in: int = 0
    rows_out: int = 0
    steps: list[CleaningStep] = field(default_factory=list)

    def record(self, action: str, rows_affected: int, detail: str = "") -> None:
        if rows_affected > 0:
            self.steps.append(CleaningStep(action, int(rows_affected), detail))

    @property
    def rows_dropped(self) -> int:
        return self.rows_in - self.rows_out

    @property
    def total_fixes(self) -> int:
        return sum(step.rows_affected for step in self.steps)

    def to_frame(self) -> pd.DataFrame:
        if not self.steps:
            return pd.DataFrame(columns=["Fix applied", "Rows", "Detail"])
        return pd.DataFrame(
            [{"Fix applied": s.action, "Rows": s.rows_affected, "Detail": s.detail} for s in self.steps]
        )


def _squeeze_text(series: pd.Series) -> pd.Series:
    """Trim, collapse internal whitespace and blank out empty strings."""
    cleaned = series.astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
    return cleaned.replace({"": pd.NA})


def _map_vocabulary(
    series: pd.Series, synonyms: dict[str, str], fallback: str | None
) -> tuple[pd.Series, pd.Series]:
    """Collapse free text onto a controlled vocabulary.

    Returns the mapped series plus a boolean mask of values the synonym
    table did not recognise.
    """
    key = series.astype("string").str.strip().str.lower().str.replace(r"\s+", " ", regex=True)
    mapped = key.map(synonyms)
    unmapped = mapped.isna() & series.notna()
    # Anything not in the synonym table keeps its own title-cased spelling
    # (a genuinely new source type) unless a fallback is supplied.
    if fallback is None:
        mapped = mapped.fillna(series.astype("string").str.strip().str.title())
    else:
        mapped = mapped.fillna(fallback)
    return mapped.astype("string"), unmapped


def _parse_dates(series: pd.Series) -> pd.Series:
    """Parse dates written in any of the layouts in :data:`DATE_FORMATS`."""
    raw = series.astype("string").str.strip()
    parsed = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")

    for fmt in DATE_FORMATS:
        pending = parsed.isna() & raw.notna()
        if not pending.any():
            break
        attempt = pd.to_datetime(raw[pending], format=fmt, errors="coerce")
        parsed.loc[pending] = attempt

    pending = parsed.isna() & raw.notna()
    if pending.any():
        parsed.loc[pending] = pd.to_datetime(raw[pending], errors="coerce", format="mixed")
    return parsed


def _to_number(series: pd.Series) -> pd.Series:
    """Coerce to numeric, tolerating thousands separators and stray units."""
    text = series.astype("string").str.replace(r"[,\s]", "", regex=True)
    text = text.str.replace(r"[^0-9.\-]", "", regex=True)
    # Always float: a nullable integer dtype would reject the medians used
    # for imputation further down.
    return pd.to_numeric(text, errors="coerce").astype("float64")


def clean_sources(raw: pd.DataFrame, today: datetime | None = None) -> tuple[pd.DataFrame, CleaningReport]:
    """Clean a raw registry and return ``(clean_frame, report)``."""
    report = CleaningReport(rows_in=len(raw))
    frame = raw.copy()

    # -- Ensure every canonical column exists -------------------------------
    for column in CANONICAL_COLUMNS:
        if column not in frame.columns:
            frame[column] = pd.NA
            report.record("Added missing column", len(frame), f"`{column}` was absent; filled as unknown")

    # -- Whitespace and casing ---------------------------------------------
    for column in ("area", "district", "province", "contaminant"):
        before = frame[column].astype("string")
        squeezed = _squeeze_text(before)
        changed = (before.fillna("\x00") != squeezed.fillna("\x00")).sum()
        frame[column] = squeezed
        report.record("Trimmed / normalised text", changed, f"`{column}`")

    # Area names arrive in mixed case ("ORANGI TOWN" vs "Orangi Town"), which
    # would otherwise split one locality into two.
    before_titled = frame["area"].copy()
    frame["area"] = frame["area"].str.title()
    report.record(
        "Standardised locality casing",
        int((before_titled.fillna("\x00") != frame["area"].fillna("\x00")).sum()),
        "so one locality is not counted as several",
    )

    # -- Rows with no locality are unusable --------------------------------
    no_area = frame["area"].isna()
    if no_area.any():
        report.record("Dropped rows with no locality", int(no_area.sum()), "cannot be assigned to any area")
        frame = frame[~no_area].copy()

    # -- Controlled vocabularies -------------------------------------------
    frame["water_quality_status"], unmapped_quality = _map_vocabulary(
        frame["water_quality_status"], QUALITY_SYNONYMS, QUALITY_UNKNOWN
    )
    report.record(
        "Mapped free-text water quality to Safe / Unsafe / Needs Inspection",
        int(unmapped_quality.sum() + frame["water_quality_status"].eq(QUALITY_UNKNOWN).sum()),
        "unrecognised or blank entries recorded as Unknown, not silently Safe",
    )

    frame["functional_status"], _ = _map_vocabulary(
        frame["functional_status"], FUNCTIONAL_SYNONYMS, FUNC_UNKNOWN
    )
    frame["source_type"], _ = _map_vocabulary(frame["source_type"], SOURCE_TYPE_SYNONYMS, None)

    frame["contaminant"] = frame["contaminant"].fillna("Not recorded").replace({"None": "None detected"})

    # -- Dates --------------------------------------------------------------
    frame["last_inspection_date"] = _parse_dates(frame["last_inspection_date"])
    missing_dates = frame["last_inspection_date"].isna()
    report.record(
        "Parsed mixed date formats",
        int((~missing_dates).sum()),
        "accepted YYYY-MM-DD, DD/MM/YYYY, DD-Mon-YYYY and similar",
    )
    report.record(
        "Flagged missing inspection dates",
        int(missing_dates.sum()),
        "treated as never inspected (worst case) rather than dropped",
    )
    frame["inspection_date_missing"] = missing_dates

    reference = pd.Timestamp(today) if today is not None else pd.Timestamp.today().normalize()
    future = frame["last_inspection_date"] > reference
    if future.any():
        report.record("Cleared future inspection dates", int(future.sum()), "typing error, e.g. wrong year")
        frame.loc[future, "last_inspection_date"] = pd.NaT
        frame.loc[future, "inspection_date_missing"] = True

    # -- Numbers ------------------------------------------------------------
    population = _to_number(frame["population_served"])
    bad_population = population.isna() | (population <= 0)
    # Impute from the same locality first, then the same source type, then
    # the dataset median -- a blank must not read as "nobody lives here".
    frame["population_served"] = population
    filled = frame.groupby("area")["population_served"].transform(
        lambda values: values.fillna(values.median())
    )
    filled = filled.fillna(frame.groupby("source_type")["population_served"].transform("median"))
    filled = filled.fillna(population.median())
    frame["population_served"] = filled.fillna(0).round().astype(int)
    report.record(
        "Filled missing population served",
        int(bad_population.sum()),
        "median of the same locality, then the same source type",
    )
    frame["population_imputed"] = bad_population.fillna(False)

    complaints = _to_number(frame["complaint_count"])
    bad_complaints = complaints.isna() | (complaints < 0)
    frame["complaint_count"] = complaints.where(~bad_complaints, 0).fillna(0).round().astype(int)
    report.record(
        "Repaired complaint counts",
        int(bad_complaints.sum()),
        "blank or negative values set to 0",
    )

    for column in ("latitude", "longitude"):
        frame[column] = _to_number(frame[column])

    # -- Identifiers and duplicates ----------------------------------------
    missing_id = frame["source_id"].isna()
    if missing_id.any():
        frame.loc[missing_id, "source_id"] = [
            f"AUTO-{i:04d}" for i in range(1, int(missing_id.sum()) + 1)
        ]
        report.record("Generated missing source IDs", int(missing_id.sum()), "prefixed `AUTO-`")
    frame["source_id"] = frame["source_id"].astype("string").str.strip()

    exact_dupes = frame.duplicated(subset=CANONICAL_COLUMNS, keep="first")
    if exact_dupes.any():
        report.record("Removed identical duplicate rows", int(exact_dupes.sum()))
        frame = frame[~exact_dupes].copy()

    # Same source recorded twice with different inspection dates: keep the
    # most recent record, which is the one a field team would trust.
    frame = frame.sort_values("last_inspection_date", ascending=False, na_position="last")
    id_dupes = frame.duplicated(subset=["source_id"], keep="first")
    if id_dupes.any():
        report.record(
            "Resolved duplicate source IDs",
            int(id_dupes.sum()),
            "kept the most recent inspection record for each source",
        )
        frame = frame[~id_dupes].copy()

    # -- Derived fields -----------------------------------------------------
    days = (reference - frame["last_inspection_date"]).dt.days
    frame["days_since_inspection"] = days
    frame["reference_date"] = reference

    frame = frame.sort_values(["area", "source_id"]).reset_index(drop=True)
    report.rows_out = len(frame)
    return frame, report
