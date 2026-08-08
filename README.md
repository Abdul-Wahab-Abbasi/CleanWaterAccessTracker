# 💧 CleanWater Access Tracker

**Turn a messy field register into a ranked list of where to send the water tanker first.**

A decision-support tool for NGO field officers and local councils monitoring drinking-water
sources in Pakistan — contamination, shortages and pump breakdowns. It cleans the register,
scores every source for urgency, and writes a plain-text brief naming the locations that need
attention now.

---

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

pip install -r requirements.txt
streamlit run app.py
```

The app opens at `http://localhost:8501`. Click **Use the sample dataset** in the sidebar to
explore 24 localities across Pakistan, or upload your own CSV.

---

## What it does

| Requirement | Where it lives | What actually happens |
|---|---|---|
| **Data loading** | `data/loader.py` | Reads a CSV, normalises headers, accepts common alternative column names (`locality` → `area`, `pop_served` → `population_served`, …) and fails with a clear message if a required column is missing. |
| **Data cleaning (Pandas)** | `data/cleaning.py` | Four date layouts parsed, free-text status mapped to a controlled vocabulary, blank populations imputed from the locality median, negative complaint counts repaired, duplicate source IDs resolved by keeping the most recent inspection. **Every repair is recorded** and shown in the *Data quality* tab. |
| **Statistics (NumPy)** | `analysis/statistics.py` | Ten headline figures, each paired with the question it answers — average population per contaminated source, share overdue for inspection, population-weighted urgency, and more. |
| **Visualisations (Matplotlib)** | `viz/charts.py` | Seven charts: urgency ranking, complaint trend, status mix by locality, exposure by source type, inspection backlog, budget coverage curve, score breakdown. Light and dark themes, each stepped for its own surface. |
| **Priority action report** | `analysis/report.py` | Plain text naming the top 3–15 locations with evidence, a recommended intervention and the three sources to start with. Downloadable as `.txt`. |
| **GUI** | `ui/` | A six-tab Streamlit app with one filter row scoping every view. No code required. |

---

## The urgency score

Every source is scored **out of 100**:

| Component | Max | How it is measured |
|---|---:|---|
| Water quality | 40 | Unsafe in full, Needs Inspection at 55%, unrecorded at 45%, Safe at zero |
| Population exposed | 25 | Served population × quality risk, log-scaled so one mega-scheme cannot flatten the rest |
| Time since inspection | 15 | Linear, saturating at 360 days; a missing date counts as never inspected |
| Complaint pressure | 12 | Complaints per 1,000 people served, capped at the 90th percentile |
| Whether it works | 8 | Broken in full, partially working at half |

A **locality's** score is the *population-weighted mean* of its sources. That single choice is
what stops a contaminated hand pump serving 40 people from outranking a failing scheme serving
4,000 — and it is why localities use their own band thresholds (Critical from 60) rather than
the source thresholds (Critical from 70): an average is naturally compressed toward the middle.

Every assumption is laid out, arguable and re-tunable, in `src/cleanwater/config.py` and in the
app's **Method** tab.

---

## Project layout

```
CleanWaterAccessTracker/
├── app.py                     # Streamlit entry point (thin — just wires up src/)
├── requirements.txt
├── pyproject.toml
├── .streamlit/config.toml
│
├── data/
│   ├── water_sources_pakistan.csv      # 347 rows, deliberately messy
│   └── complaints_log_pakistan.csv     # 7,562 dated complaints
│
├── scripts/
│   ├── generate_dataset.py    # rebuilds the sample data (fixed seed)
│   └── export_charts.py       # renders every chart to PNG + the report to .txt
│
├── src/cleanwater/
│   ├── config.py              # schema, vocabularies, scoring model
│   ├── pipeline.py            # one call: raw CSV → finished analysis
│   ├── data/
│   │   ├── loader.py          # CSV reading, header normalisation
│   │   └── cleaning.py        # Pandas repairs + the audit trail
│   ├── analysis/
│   │   ├── statistics.py      # NumPy headline figures
│   │   ├── scoring.py         # NumPy urgency model, area rollup
│   │   └── report.py          # the plain-text priority brief
│   ├── viz/
│   │   ├── theme.py           # palette, light & dark
│   │   └── charts.py          # Matplotlib figures (no Streamlit imports)
│   └── ui/
│       ├── app.py             # shell: sidebar, filter row, tabs
│       ├── state.py           # session data + filtering
│       ├── components.py      # stat tiles, chart cards, table twins
│       └── views/             # one module per tab
│
└── tests/                     # 36 tests over cleaning, scoring and charts
```

The dependency direction is one-way: `ui → pipeline → analysis → data → config`. Nothing in
`analysis/` or `viz/` imports Streamlit, so the same logic runs from a script, a notebook or a
test.

---

## The dataset

`data/water_sources_pakistan.csv` covers 24 localities across all four provinces — Karachi's
katchi abadis, the Tharparkar desert, Larkana, south Punjab, Peshawar's peri-urban belt and
Balochistan — with contaminant profiles that match what is actually reported in each
(arsenic in the Indus belt, fluoride and salinity in Thar, turbidity in flood-affected south
Punjab).

It is **deliberately messy**, because a clean sample would not prove the cleaning works:

- inspection dates in four different layouts, 6% missing entirely
- water quality typed as `Unsafe`, `un-safe`, `Contaminated`, `Unfit`, `N/A`, `?`, blank
- populations with thousands separators, some blank
- negative complaint counts
- locality names in mixed case with stray whitespace (`  ORANGI TOWN `)
- four duplicated source IDs, two rows with no locality at all

The cleaner applies **459 recorded repairs** and drops 6 unusable rows out of 347.

Regenerate it (or make a bigger one) with:

```bash
python scripts/generate_dataset.py
```

### Using your own data

Upload any CSV with at least `area`, `water_quality_status` and `population_served`. These
columns are used when present: `source_id`, `district`, `province`, `source_type`,
`contaminant`, `functional_status`, `last_inspection_date`, `complaint_count`, `latitude`,
`longitude`. Common alternative spellings are recognised automatically.

An optional complaints log (`source_id`, `complaint_date`) enables the trend chart. Without
it, everything else still works and the Trends tab says so.

---

## Exporting for a deck or a printed brief

```bash
python scripts/export_charts.py --theme light     # → exports/*.png + the report as .txt
python scripts/export_charts.py --theme dark
```

## Tests

```bash
pip install pytest
python -m pytest
```

36 tests covering the cleaning rules (each messy-data case has its own test), the scoring model
(including the population-weighting property that the whole ranking depends on) and chart
rendering in both themes.

---

## Deploying

The app is deployment-ready as-is — no secrets, no database, sample data committed.

**Streamlit Community Cloud** (easiest):

1. Push this repository to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io) → **New app**.
3. Point it at your repo, branch `main`, main file `app.py`.
4. Deploy. `requirements.txt` and `.streamlit/config.toml` are picked up automatically.

**Hugging Face Spaces**: create a Space with the *Streamlit* SDK and push this repository;
`app.py` is detected automatically.

**Render**: a Web Service with build command `pip install -r requirements.txt` and start
command `streamlit run app.py --server.port $PORT --server.address 0.0.0.0`.

> The map in the *Source register* tab fetches its base tiles from the internet. Everything
> else works fully offline.

---

## What this does not do

It ranks where to look first. It does not confirm what you will find — no scoring model
replaces a field visit, and the report says so on its last line.
