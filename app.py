"""CleanWater Access Tracker — Streamlit entry point.

Run with::

    streamlit run app.py

This file stays deliberately thin: it only puts ``src/`` on the import path
(so the app works from a clean checkout without an install step) and hands
over to :func:`cleanwater.ui.app.main`.
"""

from __future__ import annotations

import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from cleanwater.ui.app import main  # noqa: E402

main()
