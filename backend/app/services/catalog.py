"""Catalog queries and serializers.

Public and customer product payloads never include purchase_price.
sale_price is included only when public_prices_enabled is true.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, contains_eager

from app.catalog_data import ALLOWED_UNITS
from app.config import get_settings
from app.models import Category, Product
from app.utils import isoformat_utc, like_pattern

MAX_IMAGE_BYTES = 5 * 1024 * 1024


def paginate(db: Session, stmt, page: int, page_size: int):
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).unique().all()
    return list(rows), int(total)


def serialize_public_product(product: Product, *, prices_enabled: bool) -> dict:
    data = {
        "id": product.id,
        "sku": product.sku,
        "name": product.name,
        "description": product.description,
        "image_path": product.image_path,
        "image_alt": product.image_alt,
        "image_status": product.image_status,
        "unit": product.unit,
        "min_qty_milli": product.min_qty_milli,
        "step_qty_milli": product.step_qty_milli,
        "category_id": product.category_id,
        "category_slug": product.category.slug,
        "category_name": product.category.name,
    }
    if prices_enabled:
        data["sale_price_minor"] = product.sale_price_minor
    return data


def serialize_admin_product(product: Product) -> dict:
    return {
        "id": product.id,
        "sku": product.sku,
        "name": product.name,
        "source_name": product.source_name,
        "source_row": product.source_row,
        "description": product.description,
        "image_path": product.image_path,
        "image_alt": product.image_alt,
        "image_status": product.image_status,
        "unit": product.unit,
        "min_qty_milli": product.min_qty_milli,
        "step_qty_milli": product.step_qty_milli,
        "purchase_price_minor": product.purchase_price_minor,
        "sale_price_minor": product.sale_price_minor,
        "is_active": product.is_active,
        "sort_order": product.sort_order,
        "category_id": product.category_id,
        "category_slug": product.category.slug,
        "category_name": product.category.name,
        "updated_at": isoformat_utc(product.updated_at),
    }


def serialize_category(category: Category) -> dict:
    return {
        "id": category.id,
        "name": category.name,
        "slug": category.slug,
        "sort_order": category.sort_order,
        "is_active": category.is_active,
    }


def list_public_products(db: Session, *, q: str | None, category: str | None, page: int, page_size: int):
    stmt = (
        select(Product)
        .join(Category, Product.category_id == Category.id)
        .options(contains_eager(Product.category))
        .where(Product.is_active.is_(True), Category.is_active.is_(True))
    )
    if category:
        stmt = stmt.where(Category.slug == category)
    if q and q.strip():
        pattern = like_pattern(q.strip())
        stmt = stmt.where(
            or_(
                func.py_lower(Product.name).like(pattern, escape="\\"),
                func.py_lower(Product.source_name).like(pattern, escape="\\"),
                func.py_lower(Product.sku).like(pattern, escape="\\"),
            )
        )
    stmt = stmt.order_by(Category.sort_order, Product.sort_order, Product.id)
    return paginate(db, stmt, page, page_size)


def get_public_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None or not product.is_active or not product.category.is_active:
        raise HTTPException(status_code=404, detail="Товар не найден")
    return product


def list_categories(db: Session, *, include_inactive: bool):
    stmt = select(Category).order_by(Category.sort_order, Category.name)
    if not include_inactive:
        stmt = stmt.where(Category.is_active.is_(True))
    return db.scalars(stmt).all()


def ensure_unit_rules(unit: str | None, min_qty: int | None, step_qty: int | None) -> None:
    if unit is not None and unit not in ALLOWED_UNITS:
        raise HTTPException(status_code=400, detail="Недопустимая единица измерения")
    if unit is not None and (min_qty is None or step_qty is None):
        raise HTTPException(
            status_code=400,
            detail="Для единицы измерения укажите минимальное количество и шаг",
        )


def save_product_image(product: Product, data: bytes) -> str:
    if not data:
        raise HTTPException(status_code=400, detail="Файл пустой")
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=400, detail="Изображение больше 5 МБ")
    ext = _detect_image(data)
    if ext is None:
        raise HTTPException(status_code=400, detail="Допустимы только JPEG, PNG и WebP")
    root = Path(get_settings().media_root)
    try:
        folder = root / "products"
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Хранилище изображений недоступно") from exc
    name = f"{uuid.uuid4().hex}.{ext}"
    target = folder / name
    target.write_bytes(data)
    _remove_old_image(product.image_path)
    product.image_path = f"/media/products/{name}"
    return product.image_path


def _detect_image(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def _remove_old_image(image_path: str | None) -> None:
    if not image_path or not image_path.startswith("/media/"):
        return
    root = Path(get_settings().media_root).resolve()
    relative = image_path.removeprefix("/media/")
    full = (root / relative).resolve()
    if root not in full.parents:
        return
    if full.is_file():
        full.unlink()
