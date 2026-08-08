"""Render every chart to PNG, outside Streamlit.

Useful for a slide deck, a printed brief, or eyeballing a change to the
theme::

    python scripts/export_charts.py --out exports --theme light
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from cleanwater import run_pipeline  # noqa: E402
from cleanwater.data.loader import load_bundled_complaints, load_bundled_sources  # noqa: E402
from cleanwater.viz import (  # noqa: E402
    area_urgency_ranking,
    complaint_trend,
    coverage_curve,
    inspection_recency,
    population_at_risk_by_type,
    score_breakdown,
    status_distribution,
)
from cleanwater.viz.theme import get_theme  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="exports", help="output directory")
    parser.add_argument("--theme", default="light", choices=["light", "dark"])
    parser.add_argument("--dpi", type=int, default=140)
    args = parser.parse_args()

    out_dir = PROJECT_ROOT / args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    theme = get_theme(args.theme)

    analysis = run_pipeline(load_bundled_sources(), load_bundled_complaints())

    figures = {
        "01-area-urgency-ranking": area_urgency_ranking(analysis.areas, theme),
        "02-complaint-trend": complaint_trend(analysis.trend, theme),
        "03-status-distribution": status_distribution(analysis.scored, theme),
        "04-population-at-risk-by-type": population_at_risk_by_type(analysis.scored, theme),
        "05-inspection-backlog": inspection_recency(analysis.scored, theme),
        "06-coverage-curve": coverage_curve(analysis.scored, theme),
        "07-score-breakdown": score_breakdown(analysis.areas.iloc[0], theme),
    }

    for name, figure in figures.items():
        path = out_dir / f"{name}-{args.theme}.png"
        figure.savefig(path, dpi=args.dpi, bbox_inches="tight")
        print(f"wrote {path.relative_to(PROJECT_ROOT)}")

    report_path = out_dir / "priority-action-report.txt"
    report_path.write_text(analysis.report_text(), encoding="utf-8")
    print(f"wrote {report_path.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
