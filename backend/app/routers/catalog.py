from fastapi import APIRouter, Query

from app.deps import Db
from app.services.catalog import (
    get_public_product,
    list_categories,
    list_public_products,
    serialize_category,
    serialize_public_product,
)
from app.services.settings_store import public_prices_enabled, public_settings

router = APIRouter(tags=["catalog"])


@router.get("/categories")
def categories(db: Db):
    rows = list_categories(db, include_inactive=False)
    return {"items": [serialize_category(row) for row in rows]}


@router.get("/products")
def products(
    db: Db,
    q: str | None = None,
    category: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
):
    enabled = public_prices_enabled(db)
    rows, total = list_public_products(db, q=q, category=category, page=page, page_size=page_size)
    return {
        "items": [serialize_public_product(row, prices_enabled=enabled) for row in rows],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@router.get("/products/{product_id}")
def product_detail(product_id: int, db: Db):
    enabled = public_prices_enabled(db)
    product = get_public_product(db, product_id)
    return serialize_public_product(product, prices_enabled=enabled)


@router.get("/settings/public")
def settings_public(db: Db):
    return public_settings(db)
