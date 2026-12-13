"""Idempotent catalog import from Appendix A embedded in the application.

Excel is intentionally not parsed: spreadsheet prices are not confirmed
purchase prices, and zeros must not become free goods. Re-running inserts
missing SKUs only and does not overwrite unit, prices or is_active.

TEMPORARY units for new rows are documented in scripts/seed_catalog.py.

Usage (from backend/):
    python scripts/import_catalog.py
    python scripts/import_catalog.py --database-url sqlite:////data/boyarskiy.db
"""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if __name__ == "__main__":
    seed = ROOT / "scripts" / "seed_catalog.py"
    sys.argv[0] = str(seed)
    runpy.run_path(str(seed), run_name="__main__")
