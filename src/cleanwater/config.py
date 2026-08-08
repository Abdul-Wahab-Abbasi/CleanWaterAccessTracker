"""Central configuration: schema, vocabularies and the scoring model.

Everything that a field officer might want to re-tune (what counts as
"overdue", how much weight contamination carries versus complaints) lives
here rather than being scattered through the analysis code.
"""

from __future__ import annotations

from pathlib import Path

# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------

PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_ROOT.parents[1]
DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DATASET = DATA_DIR / "water_sources_pakistan.csv"

# --------------------------------------------------------------------------
# Canonical schema
# --------------------------------------------------------------------------

#: Columns the rest of the application is allowed to assume exist.
CANONICAL_COLUMNS = [
    "source_id",
    "area",
    "district",
    "province",
    "source_type",
    "water_quality_status",
    "contaminant",
    "functional_status",
    "last_inspection_date",
    "population_served",
    "complaint_count",
    "latitude",
    "longitude",
]

REQUIRED_COLUMNS = ["area", "water_quality_status", "population_served"]

#: Header spellings seen in the field mapped onto the canonical name.
COLUMN_ALIASES = {
    "id": "source_id",
    "sourceid": "source_id",
    "source_code": "source_id",
    "locality": "area",
    "area_name": "area",
    "union_council": "area",
    "town": "area",
    "tehsil": "district",
    "city": "district",
    "region": "province",
    "type": "source_type",
    "water_source_type": "source_type",
    "quality": "water_quality_status",
    "water_quality": "water_quality_status",
    "status": "water_quality_status",
    "water_status": "water_quality_status",
    "contamination": "contaminant",
    "contaminant_type": "contaminant",
    "pump_status": "functional_status",
    "working_status": "functional_status",
    "condition": "functional_status",
    "inspection_date": "last_inspection_date",
    "last_inspected": "last_inspection_date",
    "date_of_inspection": "last_inspection_date",
    "population": "population_served",
    "people_served": "population_served",
    "pop_served": "population_served",
    "complaints": "complaint_count",
    "no_of_complaints": "complaint_count",
    "lat": "latitude",
    "lng": "longitude",
    "long": "longitude",
}

# --------------------------------------------------------------------------
# Controlled vocabularies
# --------------------------------------------------------------------------

QUALITY_SAFE = "Safe"
QUALITY_UNSAFE = "Unsafe"
QUALITY_NEEDS_INSPECTION = "Needs Inspection"
QUALITY_UNKNOWN = "Unknown"

QUALITY_LEVELS = [
    QUALITY_SAFE,
    QUALITY_NEEDS_INSPECTION,
    QUALITY_UNSAFE,
    QUALITY_UNKNOWN,
]

#: Free-text spellings collapsed onto the controlled vocabulary. Keys are
#: compared after lowercasing and squeezing internal whitespace.
QUALITY_SYNONYMS = {
    "safe": QUALITY_SAFE,
    "safe / potable": QUALITY_SAFE,
    "potable": QUALITY_SAFE,
    "clean": QUALITY_SAFE,
    "ok": QUALITY_SAFE,
    "pass": QUALITY_SAFE,
    "passed": QUALITY_SAFE,
    "fit for drinking": QUALITY_SAFE,
    "unsafe": QUALITY_UNSAFE,
    "un-safe": QUALITY_UNSAFE,
    "un safe": QUALITY_UNSAFE,
    "not safe": QUALITY_UNSAFE,
    "contaminated": QUALITY_UNSAFE,
    "contamination": QUALITY_UNSAFE,
    "polluted": QUALITY_UNSAFE,
    "fail": QUALITY_UNSAFE,
    "failed": QUALITY_UNSAFE,
    "unfit": QUALITY_UNSAFE,
    "unfit for drinking": QUALITY_UNSAFE,
    "needs inspection": QUALITY_NEEDS_INSPECTION,
    "need inspection": QUALITY_NEEDS_INSPECTION,
    "needs testing": QUALITY_NEEDS_INSPECTION,
    "to be tested": QUALITY_NEEDS_INSPECTION,
    "pending": QUALITY_NEEDS_INSPECTION,
    "pending test": QUALITY_NEEDS_INSPECTION,
    "under review": QUALITY_NEEDS_INSPECTION,
    "inspection due": QUALITY_NEEDS_INSPECTION,
    "unknown": QUALITY_UNKNOWN,
    "n/a": QUALITY_UNKNOWN,
    "na": QUALITY_UNKNOWN,
    "-": QUALITY_UNKNOWN,
    "?": QUALITY_UNKNOWN,
    "not recorded": QUALITY_UNKNOWN,
    "no data": QUALITY_UNKNOWN,
}

FUNC_WORKING = "Working"
FUNC_PARTIAL = "Partially Working"
FUNC_BROKEN = "Broken"
FUNC_UNKNOWN = "Unknown"

FUNCTIONAL_LEVELS = [FUNC_WORKING, FUNC_PARTIAL, FUNC_BROKEN, FUNC_UNKNOWN]

FUNCTIONAL_SYNONYMS = {
    "working": FUNC_WORKING,
    "functional": FUNC_WORKING,
    "operational": FUNC_WORKING,
    "running": FUNC_WORKING,
    "ok": FUNC_WORKING,
    "yes": FUNC_WORKING,
    "partially working": FUNC_PARTIAL,
    "partial": FUNC_PARTIAL,
    "partly working": FUNC_PARTIAL,
    "low flow": FUNC_PARTIAL,
    "intermittent": FUNC_PARTIAL,
    "needs repair": FUNC_PARTIAL,
    "broken": FUNC_BROKEN,
    "not working": FUNC_BROKEN,
    "non functional": FUNC_BROKEN,
    "non-functional": FUNC_BROKEN,
    "out of order": FUNC_BROKEN,
    "dry": FUNC_BROKEN,
    "no": FUNC_BROKEN,
    "unknown": FUNC_UNKNOWN,
    "n/a": FUNC_UNKNOWN,
    "na": FUNC_UNKNOWN,
    "-": FUNC_UNKNOWN,
    "": FUNC_UNKNOWN,
}

SOURCE_TYPE_SYNONYMS = {
    "hand pump": "Hand Pump",
    "handpump": "Hand Pump",
    "hand-pump": "Hand Pump",
    "hp": "Hand Pump",
    "bore hole": "Motorized Borehole",
    "borehole": "Motorized Borehole",
    "motorized borehole": "Motorized Borehole",
    "motorised borehole": "Motorized Borehole",
    "tube well": "Tube Well",
    "tubewell": "Tube Well",
    "dug well": "Dug Well",
    "open well": "Dug Well",
    "piped supply": "Piped Supply",
    "piped water": "Piped Supply",
    "water supply line": "Piped Supply",
    "filtration plant": "Filtration Plant",
    "ro plant": "Filtration Plant",
    "reverse osmosis plant": "Filtration Plant",
    "tanker point": "Water Tanker Point",
    "water tanker point": "Water Tanker Point",
    "tanker stand": "Water Tanker Point",
}

#: Date layouts accepted from field spreadsheets, tried in order.
DATE_FORMATS = [
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%m/%d/%Y",
    "%d %b %Y",
    "%d-%b-%Y",
    "%b %d, %Y",
    "%Y/%m/%d",
]

# --------------------------------------------------------------------------
# Scoring model
# --------------------------------------------------------------------------

#: A source inspected longer ago than this is considered overdue.
INSPECTION_OVERDUE_DAYS = 180

#: Days since inspection at which the recency component saturates.
INSPECTION_SATURATION_DAYS = 2 * INSPECTION_OVERDUE_DAYS

#: Urgency components and the maximum points each can contribute. They sum
#: to 100, so a source's score reads directly as "out of 100".
SCORE_WEIGHTS = {
    "quality": 40,
    "population": 25,
    "inspection": 15,
    "complaints": 12,
    "functionality": 8,
}

#: Share of the served population treated as exposed, per quality status.
QUALITY_RISK_FACTOR = {
    QUALITY_UNSAFE: 1.00,
    QUALITY_NEEDS_INSPECTION: 0.55,
    QUALITY_UNKNOWN: 0.45,
    QUALITY_SAFE: 0.00,
}

FUNCTIONAL_RISK_FACTOR = {
    FUNC_BROKEN: 1.00,
    FUNC_PARTIAL: 0.50,
    FUNC_UNKNOWN: 0.35,
    FUNC_WORKING: 0.00,
}

#: Urgency bands for an individual source. Ordered high to low; the first
#: matching floor wins.
PRIORITY_BANDS = [
    ("Critical", 70.0),
    ("High", 50.0),
    ("Moderate", 30.0),
    ("Low", 0.0),
]

#: Bands for a *locality*. An area score is a population-weighted mean, so
#: it is naturally compressed towards the middle -- a locality where every
#: source averages 60 is in far worse shape than a single source scoring 60.
#: These thresholds are set for that distribution, not borrowed from the
#: source scale.
AREA_BANDS = [
    ("Critical", 60.0),
    ("High", 45.0),
    ("Moderate", 30.0),
    ("Low", 0.0),
]

#: How many locations the priority action report names.
REPORT_TOP_N = 5
