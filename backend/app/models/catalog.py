from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, UTCDateTime
from app.utils import utcnow


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True, server_default="1")


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint(
            "unit IS NULL OR unit IN ('кг','шт','упаковка','ящик','ведро','пучок')",
            name="ck_products_unit",
        ),
        CheckConstraint("min_qty_milli IS NULL OR min_qty_milli > 0", name="ck_products_min_qty"),
        CheckConstraint("step_qty_milli IS NULL OR step_qty_milli > 0", name="ck_products_step_qty"),
        CheckConstraint(
            "purchase_price_minor IS NULL OR purchase_price_minor >= 0",
            name="ck_products_purchase",
        ),
        CheckConstraint(
            "sale_price_minor IS NULL OR sale_price_minor >= 0",
            name="ck_products_sale",
        ),
        Index("ix_products_category_active", "category_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False)
    sku: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    source_name: Mapped[str | None] = mapped_column(String(300))
    source_row: Mapped[int | None] = mapped_column()
    description: Mapped[str | None] = mapped_column(Text)
    image_path: Mapped[str | None] = mapped_column(String(300))
    image_alt: Mapped[str | None] = mapped_column(String(300))
    image_status: Mapped[str | None] = mapped_column(String(40))
    unit: Mapped[str | None] = mapped_column(String(32))
    min_qty_milli: Mapped[int | None] = mapped_column()
    step_qty_milli: Mapped[int | None] = mapped_column()
    purchase_price_minor: Mapped[int | None] = mapped_column()
    sale_price_minor: Mapped[int | None] = mapped_column()
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True, server_default="1")
    sort_order: Mapped[int] = mapped_column(nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)

    category: Mapped[Category] = relationship()
