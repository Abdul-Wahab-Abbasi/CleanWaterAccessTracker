"""Reading water-source registries and complaint logs from CSV."""

from __future__ import annotations

from pathlib import Path
from typing import IO

import pandas as pd

from ..config import COLUMN_ALIASES, DATA_DIR, DEFAULT_DATASET, REQUIRED_COLUMNS

DEFAULT_COMPLAINTS_LOG = DATA_DIR / "complaints_log_pakistan.csv"

#: Cell values that mean "nothing was recorded here".
NULL_TOKENS = ["", " ", "-", "--", "n/a", "N/A", "na", "NA", "null", "NULL", "None", "?", "nan"]


class DatasetError(ValueError):
    """Raised when a CSV cannot be used as a water-source registry."""


def normalise_headers(frame: pd.DataFrame) -> pd.DataFrame:
    """Lower-case, snake_case and de-alias the column names."""
    renamed = {}
    for column in frame.columns:
        key = str(column).strip().lower().replace(" ", "_").replace("-", "_")
        while "__" in key:
            key = key.replace("__", "_")
        renamed[column] = COLUMN_ALIASES.get(key, key)
    return frame.rename(columns=renamed)


def read_sources(source: str | Path | IO[bytes]) -> pd.DataFrame:
    """Read a water-source registry CSV into a raw (uncleaned) DataFrame.

    Only the headers are normalised here -- every value stays exactly as it
    was typed, so the cleaning step can report what it changed.
    """
    try:
        frame = pd.read_csv(source, dtype=str, keep_default_na=True, na_values=NULL_TOKENS)
    except pd.errors.EmptyDataError as exc:  # pragma: no cover - trivial guard
        raise DatasetError("The CSV file is empty.") from exc
    except Exception as exc:
        raise DatasetError(f"Could not read the CSV file: {exc}") from exc

    frame = normalise_headers(frame)

    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise DatasetError(
            "The file is missing required column(s): "
            + ", ".join(missing)
            + ". Expected at least: "
            + ", ".join(REQUIRED_COLUMNS)
            + "."
        )
    return frame


def read_complaints(source: str | Path | IO[bytes]) -> pd.DataFrame:
    """Read a dated complaints log; returns an empty frame when unavailable."""
    try:
        frame = pd.read_csv(source, dtype=str, keep_default_na=True, na_values=NULL_TOKENS)
    except Exception:
        return pd.DataFrame(columns=["complaint_id", "source_id", "area", "complaint_date", "complaint_type"])

    frame = normalise_headers(frame)
    if "complaint_date" not in frame.columns:
        for candidate in ("date", "logged_on", "reported_date"):
            if candidate in frame.columns:
                frame = frame.rename(columns={candidate: "complaint_date"})
                break

    if "complaint_date" in frame.columns:
        frame["complaint_date"] = pd.to_datetime(frame["complaint_date"], errors="coerce", format="mixed")
        frame = frame.dropna(subset=["complaint_date"])
    for column in ("area", "complaint_type", "source_id"):
        if column in frame.columns:
            frame[column] = frame[column].astype("string").str.strip()
    return frame


def load_bundled_sources() -> pd.DataFrame:
    """Load the sample registry that ships with the project."""
    if not DEFAULT_DATASET.exists():
        raise DatasetError(
            f"Sample dataset not found at {DEFAULT_DATASET}. "
            "Run `python scripts/generate_dataset.py` to build it."
        )
    return read_sources(DEFAULT_DATASET)


def load_bundled_complaints() -> pd.DataFrame:
    """Load the sample complaints log, or an empty frame if it is absent."""
    if not DEFAULT_COMPLAINTS_LOG.exists():
        return pd.DataFrame(columns=["complaint_id", "source_id", "area", "complaint_date", "complaint_type"])
    return read_complaints(DEFAULT_COMPLAINTS_LOG)
