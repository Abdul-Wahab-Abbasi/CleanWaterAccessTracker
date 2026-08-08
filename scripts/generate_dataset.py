"""Build the realistic sample dataset shipped in ``data/``.

Two CSVs are produced, mirroring how a WASH programme actually holds this
information:

* ``water_sources_pakistan.csv`` -- the source registry (one row per water
  point), deliberately *messy*: mixed date formats, free-text status
  spellings, blank cells, thousands separators, duplicate IDs.
* ``complaints_log_pakistan.csv`` -- dated community complaints, which is
  what makes a genuine complaints-over-time trend possible.

Run with::

    python scripts/generate_dataset.py

The seed is fixed, so the committed CSVs are reproducible.
"""

from __future__ import annotations

import csv
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from cleanwater.config import DATA_DIR  # noqa: E402

SEED = 20260731
SNAPSHOT = date(2026, 7, 31)
COMPLAINT_WINDOW_MONTHS = 24

# area, district, province, lat, lon, contamination_rate, breakdown_rate,
# neglect (inspection lateness multiplier), population scale, dominant contaminant
AREAS = [
    ("Orangi Town", "Karachi West", "Sindh", 24.9500, 66.9900, 0.55, 0.30, 1.8, 2600, "E. coli"),
    ("Lyari", "Karachi South", "Sindh", 24.8760, 66.9840, 0.48, 0.26, 1.6, 2300, "E. coli"),
    ("Baldia Town", "Karachi West", "Sindh", 24.9200, 66.9600, 0.44, 0.24, 1.5, 2100, "E. coli"),
    ("Korangi", "Karachi East", "Sindh", 24.8300, 67.1300, 0.38, 0.20, 1.2, 2400, "Nitrate"),
    ("Gadap Town", "Karachi Central", "Sindh", 25.0700, 67.1500, 0.35, 0.28, 1.7, 1500, "Salinity (TDS)"),
    ("Malir", "Karachi East", "Sindh", 24.8900, 67.2000, 0.30, 0.18, 1.1, 1800, "Nitrate"),
    ("Mithi", "Tharparkar", "Sindh", 24.7400, 69.8000, 0.62, 0.34, 2.1, 900, "Salinity (TDS)"),
    ("Islamkot", "Tharparkar", "Sindh", 24.7000, 70.1800, 0.58, 0.36, 2.3, 750, "Fluoride"),
    ("Chachro", "Tharparkar", "Sindh", 25.1200, 70.2300, 0.54, 0.32, 2.2, 620, "Salinity (TDS)"),
    ("Diplo", "Tharparkar", "Sindh", 24.4700, 69.5800, 0.50, 0.30, 2.0, 680, "Fluoride"),
    ("Ratodero", "Larkana", "Sindh", 27.8000, 68.2900, 0.52, 0.22, 1.6, 1400, "E. coli"),
    ("Dokri", "Larkana", "Sindh", 27.3700, 68.0900, 0.46, 0.24, 1.7, 1100, "Arsenic"),
    ("Tando Muhammad Khan", "Tando M. Khan", "Sindh", 25.1200, 68.5400, 0.49, 0.27, 1.9, 1000, "Arsenic"),
    ("Kot Lakhpat", "Lahore", "Punjab", 31.4600, 74.3200, 0.28, 0.14, 0.9, 2200, "Arsenic"),
    ("Shahdara", "Lahore", "Punjab", 31.6200, 74.2900, 0.33, 0.17, 1.0, 2000, "Arsenic"),
    ("Kasur City", "Kasur", "Punjab", 31.1200, 74.4500, 0.45, 0.19, 1.3, 1600, "Chromium"),
    ("Alipur", "Muzaffargarh", "Punjab", 29.3800, 70.9100, 0.42, 0.29, 1.8, 850, "Turbidity"),
    ("Rajanpur City", "Rajanpur", "Punjab", 29.1000, 70.3300, 0.40, 0.31, 1.9, 780, "Turbidity"),
    ("Badhber", "Peshawar", "Khyber Pakhtunkhwa", 33.9300, 71.5100, 0.36, 0.21, 1.4, 1300, "E. coli"),
    ("Mattani", "Peshawar", "Khyber Pakhtunkhwa", 33.8600, 71.5500, 0.34, 0.23, 1.5, 1100, "E. coli"),
    ("Pabbi", "Nowshera", "Khyber Pakhtunkhwa", 34.0100, 71.8000, 0.29, 0.19, 1.2, 950, "Turbidity"),
    ("Hazara Town", "Quetta", "Balochistan", 30.1500, 66.9500, 0.47, 0.33, 2.0, 1200, "Salinity (TDS)"),
    ("Sariab", "Quetta", "Balochistan", 30.1400, 67.0000, 0.43, 0.30, 1.9, 1350, "Nitrate"),
    ("Dera Bugti", "Dera Bugti", "Balochistan", 29.0300, 69.1600, 0.56, 0.38, 2.4, 520, "Salinity (TDS)"),
]

SOURCE_TYPES = [
    ("Hand Pump", 0.34),
    ("Motorized Borehole", 0.18),
    ("Tube Well", 0.13),
    ("Dug Well", 0.09),
    ("Piped Supply", 0.13),
    ("Filtration Plant", 0.07),
    ("Water Tanker Point", 0.06),
]

COMPLAINT_TYPES = [
    "No water supply",
    "Bad taste or odour",
    "Muddy / turbid water",
    "Pump not working",
    "Low pressure",
    "Salty water",
    "Skin irritation after use",
    "Stomach illness in household",
]

# Free-text spellings a field enumerator might actually type.
QUALITY_NOISE = {
    "Safe": ["Safe", "safe", "SAFE", " Safe ", "Potable", "OK", "Pass"],
    "Unsafe": ["Unsafe", "unsafe", "UNSAFE", "un-safe", "Contaminated", "Not Safe", "Unfit"],
    "Needs Inspection": [
        "Needs Inspection", "needs inspection", "Pending Test",
        "To Be Tested", "Inspection Due", "pending",
    ],
}
FUNC_NOISE = {
    "Working": ["Working", "working", "Functional", "Operational", "OK"],
    "Partially Working": ["Partially Working", "Partial", "Low Flow", "Intermittent", "Needs Repair"],
    "Broken": ["Broken", "broken", "Not Working", "Non-Functional", "Out of Order"],
}
TYPE_NOISE = {
    "Hand Pump": ["Hand Pump", "hand pump", "Handpump", "HP"],
    "Motorized Borehole": ["Motorized Borehole", "Borehole", "bore hole"],
    "Tube Well": ["Tube Well", "Tubewell", "tube well"],
    "Dug Well": ["Dug Well", "Open Well", "dug well"],
    "Piped Supply": ["Piped Supply", "Piped Water", "piped supply"],
    "Filtration Plant": ["Filtration Plant", "RO Plant", "filtration plant"],
    "Water Tanker Point": ["Water Tanker Point", "Tanker Point", "Tanker Stand"],
}

DATE_STYLES = ["%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y", "%d/%m/%Y", "%Y-%m-%d"]


def _pick(rng: np.random.Generator, options: list[str]) -> str:
    return str(rng.choice(np.array(options, dtype=object)))


def _format_date(rng: np.random.Generator, value: date) -> str:
    return value.strftime(_pick(rng, DATE_STYLES))


def _format_population(rng: np.random.Generator, value: int) -> str:
    roll = rng.random()
    if roll < 0.06:
        return ""  # enumerator left it blank
    if roll < 0.16:
        return f"{value:,}"  # thousands separator typed in
    return str(value)


def _format_complaints(rng: np.random.Generator, value: int) -> str:
    roll = rng.random()
    if roll < 0.05:
        return ""
    if roll < 0.07:
        return "-1"  # data-entry error the cleaner must catch
    return str(value)


def build_sources(rng: np.random.Generator) -> list[dict]:
    type_names = [name for name, _ in SOURCE_TYPES]
    type_probs = np.array([p for _, p in SOURCE_TYPES], dtype=float)
    type_probs /= type_probs.sum()

    rows: list[dict] = []
    counter = 1

    for area, district, province, lat, lon, contam, breakdown, neglect, pop_scale, main_contaminant in AREAS:
        n_sources = int(rng.integers(11, 19))
        for _ in range(n_sources):
            source_type = str(rng.choice(np.array(type_names, dtype=object), p=type_probs))

            # Piped supply and filtration plants serve far more people.
            multiplier = {
                "Piped Supply": 4.0,
                "Filtration Plant": 3.2,
                "Water Tanker Point": 2.4,
                "Motorized Borehole": 1.6,
                "Tube Well": 1.4,
            }.get(source_type, 1.0)
            population = int(max(60, rng.normal(pop_scale * multiplier, pop_scale * 0.45)))

            # Quality: contaminated more often where the area profile is worse,
            # and filtration plants do better than open wells.
            type_bias = {"Filtration Plant": -0.22, "Piped Supply": -0.05, "Dug Well": 0.18}.get(source_type, 0.0)
            p_unsafe = float(np.clip(contam + type_bias, 0.05, 0.85))
            roll = rng.random()
            if roll < p_unsafe:
                quality = "Unsafe"
                contaminant = main_contaminant if rng.random() < 0.7 else _pick(
                    rng, ["E. coli", "Arsenic", "Nitrate", "Fluoride", "Turbidity", "Salinity (TDS)"]
                )
            elif roll < p_unsafe + 0.22:
                quality = "Needs Inspection"
                contaminant = ""
            else:
                quality = "Safe"
                contaminant = "None"

            p_broken = float(np.clip(breakdown + (0.10 if quality == "Unsafe" else 0.0), 0.03, 0.75))
            roll = rng.random()
            if roll < p_broken:
                functional = "Broken"
            elif roll < p_broken + 0.20:
                functional = "Partially Working"
            else:
                functional = "Working"

            # Neglected areas get inspected far less often.
            days_ago = int(np.clip(rng.gamma(shape=2.0, scale=95.0 * neglect), 3, 1150))
            inspection = SNAPSHOT - timedelta(days=days_ago)

            rows.append(
                {
                    "_area_key": area,
                    "source_id": f"PK-{counter:04d}",
                    "area": area,
                    "district": district,
                    "province": province,
                    "source_type": source_type,
                    "water_quality_status": quality,
                    "contaminant": contaminant,
                    "functional_status": functional,
                    "last_inspection_date": inspection,
                    "population_served": population,
                    "latitude": round(lat + float(rng.normal(0, 0.018)), 5),
                    "longitude": round(lon + float(rng.normal(0, 0.018)), 5),
                }
            )
            counter += 1
    return rows


def build_complaints(rng: np.random.Generator, sources: list[dict]) -> tuple[list[dict], dict[str, int]]:
    """Draw dated complaints per source; returns the log and per-source totals."""
    start_month = SNAPSHOT.replace(day=1) - timedelta(days=30 * (COMPLAINT_WINDOW_MONTHS - 1))
    months: list[date] = []
    cursor = start_month.replace(day=1)
    while cursor <= SNAPSHOT:
        months.append(cursor)
        year, month = divmod(cursor.month, 12)
        cursor = date(cursor.year + year, month + 1, 1)

    log: list[dict] = []
    totals: dict[str, int] = {}

    for src in sources:
        base = {"Unsafe": 5.2, "Needs Inspection": 2.1, "Safe": 0.7}[src["water_quality_status"]]
        base *= {"Broken": 2.0, "Partially Working": 1.4, "Working": 1.0}[src["functional_status"]]
        base *= 0.6 + (src["population_served"] / 3000.0)

        expected = base
        for month in months:
            # Monsoon (Jul-Sep) drives turbidity and bacterial complaints;
            # peak summer (May-Jul) drives shortage complaints.
            seasonal = 1.0
            if month.month in (7, 8, 9):
                seasonal += 0.55
            if month.month in (5, 6, 7):
                seasonal += 0.35
            # A gentle year-on-year worsening, as reported by field teams.
            months_elapsed = (month.year - months[0].year) * 12 + (month.month - months[0].month)
            drift = 1.0 + 0.014 * months_elapsed

            lam = expected * seasonal * drift / len(months) * 3.0
            count = int(rng.poisson(max(lam, 0.0)))
            for _ in range(count):
                day = int(rng.integers(1, 29))
                when = date(month.year, month.month, day)
                if when > SNAPSHOT:
                    continue
                if src["functional_status"] != "Working" and rng.random() < 0.45:
                    ctype = "Pump not working"
                elif src["water_quality_status"] == "Unsafe" and rng.random() < 0.5:
                    ctype = _pick(rng, [
                        "Bad taste or odour", "Muddy / turbid water",
                        "Stomach illness in household", "Skin irritation after use", "Salty water",
                    ])
                else:
                    ctype = _pick(rng, COMPLAINT_TYPES)
                log.append(
                    {
                        "complaint_id": "",
                        "source_id": src["source_id"],
                        "area": src["area"],
                        "district": src["district"],
                        "complaint_date": when,
                        "complaint_type": ctype,
                    }
                )
                totals[src["source_id"]] = totals.get(src["source_id"], 0) + 1

    log.sort(key=lambda r: r["complaint_date"])
    for i, row in enumerate(log, start=1):
        row["complaint_id"] = f"C-{i:05d}"
    return log, totals


def write_sources_csv(rng: np.random.Generator, sources: list[dict], totals: dict[str, int], path: Path) -> int:
    header = [
        "source_id", "area", "district", "province", "source_type",
        "water_quality_status", "contaminant", "functional_status",
        "last_inspection_date", "population_served", "complaint_count",
        "latitude", "longitude",
    ]

    records: list[list[str]] = []
    for src in sources:
        quality_text = _pick(rng, QUALITY_NOISE[src["water_quality_status"]])
        func_text = _pick(rng, FUNC_NOISE[src["functional_status"]])
        type_text = _pick(rng, TYPE_NOISE[src["source_type"]])

        # ~6% of inspection dates never made it off the paper form.
        date_text = "" if rng.random() < 0.06 else _format_date(rng, src["last_inspection_date"])
        # A handful of area names carry stray whitespace or casing drift.
        area_text = src["area"]
        if rng.random() < 0.08:
            area_text = f"  {area_text.upper()} "
        # A few quality cells are simply unusable.
        if rng.random() < 0.03:
            quality_text = _pick(rng, ["", "N/A", "-", "?", "not recorded"])

        records.append([
            src["source_id"], area_text, src["district"], src["province"], type_text,
            quality_text, src["contaminant"], func_text, date_text,
            _format_population(rng, src["population_served"]),
            _format_complaints(rng, totals.get(src["source_id"], 0)),
            str(src["latitude"]), str(src["longitude"]),
        ])

    # Four sources were entered twice on different days -- the cleaner keeps
    # the most recently inspected copy.
    for idx in rng.choice(len(records), size=4, replace=False):
        dup = list(records[int(idx)])
        dup[8] = _format_date(rng, SNAPSHOT - timedelta(days=int(rng.integers(400, 900))))
        records.append(dup)

    # Two rows lost their locality entirely -- unusable, must be dropped.
    for idx in rng.choice(len(records), size=2, replace=False):
        orphan = list(records[int(idx)])
        orphan[0] = f"PK-9{int(idx):03d}"
        orphan[1] = "   "
        records.append(orphan)

    # Field uploads never arrive sorted.
    order = rng.permutation(len(records))
    records = [records[i] for i in order]

    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(records)
    return len(records)


def write_complaints_csv(log: list[dict], path: Path) -> int:
    header = ["complaint_id", "source_id", "area", "district", "complaint_date", "complaint_type"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        for row in log:
            writer.writerow([
                row["complaint_id"], row["source_id"], row["area"],
                row["district"], row["complaint_date"].isoformat(), row["complaint_type"],
            ])
    return len(log)


def main() -> None:
    rng = np.random.default_rng(SEED)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    sources = build_sources(rng)
    log, totals = build_complaints(rng, sources)

    n_sources = write_sources_csv(rng, sources, totals, DATA_DIR / "water_sources_pakistan.csv")
    n_complaints = write_complaints_csv(log, DATA_DIR / "complaints_log_pakistan.csv")

    print(f"Wrote {n_sources} source rows across {len(AREAS)} areas -> {DATA_DIR / 'water_sources_pakistan.csv'}")
    print(f"Wrote {n_complaints} complaint rows -> {DATA_DIR / 'complaints_log_pakistan.csv'}")


if __name__ == "__main__":
    main()
