"""Generate due recurring orders. Intended for cron every 15 minutes.

Creates an order only for the date that is `recurring_lead_days` ahead
(default 2). Does not backfill missed dates. Safe to run twice: the unique
key (recurring_id, requested_delivery_date) and an existence check skip dupes.
The first order of a schedule is never cloned for the same date.

Usage (from backend/):
    python scripts/generate_recurring.py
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
    parser = argparse.ArgumentParser(description="Generate due recurring orders")
    parser.add_argument("--database-url", default=None)
    args = parser.parse_args()
    if args.database_url:
        os.environ["DATABASE_URL"] = args.database_url

    from app.db import SessionLocal, init_db
    from app.services.recurring import generate_due_orders

    init_db()
    db = SessionLocal()
    try:
        result = generate_due_orders(db)
        db.commit()
    finally:
        db.close()
    created = result["created_order_ids"]
    missed = result["missed_schedule_ids"]
    print(f"created {len(created)} orders: {created}")
    if missed:
        print(f"missed schedules (not backfilled): {missed}")


if __name__ == "__main__":
    main()
