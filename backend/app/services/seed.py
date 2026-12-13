"""Startup seed: categories, SKUs, settings, admin.

TEMPORARY MVP convenience: products inserted by this module get unit='кг',
min_qty_milli=1000 and step_qty_milli=1000 so quantitative orders work before
an administrator confirms the real unit. purchase_price_minor and
sale_price_minor stay NULL. Repeat runs do not overwrite unit, prices or
is_active on an existing SKU.
"""

from __future__ import annotations

import json
import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.catalog_data import CATEGORIES, PRODUCTS
from app.config import get_settings
from app.models import Category, Product, Setting, User
from app.security import hash_password
from app.utils import utcnow

logger = logging.getLogger("boyarskiy.seed")

# Temporary until an admin confirms units. See module docstring.
TEMPORARY_UNIT = "кг"
TEMPORARY_MIN_QTY_MILLI = 1000
TEMPORARY_STEP_QTY_MILLI = 1000


def normalize_email(email: str) -> str:
    return email.strip().lower()


def seed_catalog(db: Session, *, only_if_empty: bool = False) -> int:
    existing = db.scalar(select(func.count()).select_from(Product)) or 0
    if only_if_empty and existing:
        return 0
    by_slug: dict[str, Category] = {}
    for slug, name, sort_order in CATEGORIES:
        category = db.scalar(select(Category).where(Category.slug == slug))
        if category is None:
            category = Category(slug=slug, name=name, sort_order=sort_order, is_active=True)
            db.add(category)
            db.flush()
        by_slug[slug] = category
    inserted = 0
    for sku, slug, name, source_name, source_row in PRODUCTS:
        found = db.scalar(select(Product).where(Product.sku == sku))
        if found is not None:
            continue
        db.add(
            Product(
                category_id=by_slug[slug].id,
                sku=sku,
                name=name,
                source_name=source_name,
                source_row=source_row,
                unit=TEMPORARY_UNIT,
                min_qty_milli=TEMPORARY_MIN_QTY_MILLI,
                step_qty_milli=TEMPORARY_STEP_QTY_MILLI,
                purchase_price_minor=None,
                sale_price_minor=None,
                is_active=True,
                sort_order=source_row,
            )
        )
        inserted += 1
    return inserted


def seed_settings(db: Session) -> None:
    settings = get_settings()
    defaults = {
        "public_prices_enabled": bool(settings.public_prices_enabled),
        "recurring_lead_days": 2,
        "contact_email": None,
        "contact_phone": None,
        "contact_note": None,
    }
    now = utcnow()
    for key, value in defaults.items():
        if db.get(Setting, key) is None:
            db.add(Setting(key=key, value_json=json.dumps(value), updated_at=now))


def seed_admin(db: Session) -> None:
    settings = get_settings()
    if not settings.admin_email or not settings.admin_password:
        logger.warning("ADMIN_EMAIL/ADMIN_PASSWORD not set; admin user was not seeded")
        return
    if len(settings.admin_password) < 8:
        logger.error("ADMIN_PASSWORD is shorter than 8 characters; admin was not seeded")
        return
    email = normalize_email(settings.admin_email)
    existing = db.scalar(select(User).where(User.email_normalized == email))
    if existing is not None:
        return
    db.add(
        User(
            email_normalized=email,
            password_hash=hash_password(settings.admin_password),
            role="admin",
            email_verified_at=utcnow(),
            is_active=True,
            contact_name="Администратор",
        )
    )
    logger.info("admin user seeded for %s", email)


def seed_all(db: Session) -> int:
    inserted = seed_catalog(db, only_if_empty=True)
    seed_settings(db)
    seed_admin(db)
    return inserted
