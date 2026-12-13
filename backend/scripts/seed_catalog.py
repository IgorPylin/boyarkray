"""Insert missing Appendix A categories and SKUs.

TEMPORARY: a newly inserted product gets unit='кг', min_qty_milli=1000 and
step_qty_milli=1000 so quantitative orders work before an admin confirms the
real unit. purchase_price_minor and sale_price_minor stay NULL.

Existing SKUs are left untouched (unit, prices, is_active, names).

Usage (from backend/):
    python scripts/seed_catalog.py
    python scripts/seed_catalog.py --database-url sqlite:///./data/boyarskiy.db
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the Boyarskiy Kray catalog")
    parser.add_argument("--database-url", default=None)
    args = parser.parse_args()
    if args.database_url:
        os.environ["DATABASE_URL"] = args.database_url

    from app.config import get_settings
    from app.db import Base, SessionLocal, engine, ensure_sqlite_parent
    from app.services.seed import seed_admin, seed_catalog, seed_settings
    import app.models  # noqa: F401

    ensure_sqlite_parent(get_settings().database_url)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        inserted = seed_catalog(db, only_if_empty=False)
        seed_settings(db)
        seed_admin(db)
        db.commit()
    finally:
        db.close()
    print(f"inserted {inserted} products")


if __name__ == "__main__":
    main()
