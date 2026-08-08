"""CleanWater Access Tracker.

A decision-support tool for NGOs and local authorities monitoring drinking
water sources: it cleans messy field registries, scores every source for
urgency, and produces a ranked, actionable list of where to go first.

Package layout::

    config.py       schema, vocabularies and the scoring model
    data/           loading (loader.py) and cleaning (cleaning.py)
    analysis/       NumPy statistics, urgency scoring, the action report
    viz/            Matplotlib theme and chart builders
    ui/             the Streamlit interface
    pipeline.py     one call from raw CSV to finished analysis
"""

from .pipeline import Analysis, run_pipeline

__version__ = "1.0.0"
__all__ = ["Analysis", "run_pipeline", "__version__"]
