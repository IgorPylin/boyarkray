from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, UTCDateTime
from app.utils import utcnow

_STATUSES = (
    "new",
    "quote_sent",
    "delivery_scheduled",
    "delivering",
    "delivered",
    "rejected",
)


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('new','quote_sent','delivery_scheduled','delivering','delivered','rejected')",
            name="ck_orders_status",
        ),
        CheckConstraint("source IN ('web','admin','recurring')", name="ck_orders_source"),
        CheckConstraint("version >= 1", name="ck_orders_version"),
        UniqueConstraint("recurring_id", "requested_delivery_date", name="uq_orders_recurring_date"),
        Index("ix_orders_customer_created", "customer_id", "created_at"),
        Index("ix_orders_status_date", "status", "requested_delivery_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="web")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="new")
    version: Mapped[int] = mapped_column(nullable=False, default=1)
    company_snapshot: Mapped[str] = mapped_column(String(300), nullable=False)
    contact_name_snapshot: Mapped[str] = mapped_column(String(200), nullable=False)
    email_snapshot: Mapped[str] = mapped_column(String(320), nullable=False)
    phone_snapshot: Mapped[str] = mapped_column(String(32), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    requested_delivery_date: Mapped[date] = mapped_column(nullable=False)
    requested_window: Mapped[str | None] = mapped_column(String(80))
    scheduled_delivery_date: Mapped[date | None] = mapped_column()
    scheduled_window: Mapped[str | None] = mapped_column(String(80))
    customer_comment: Mapped[str | None] = mapped_column(Text)
    admin_note: Mapped[str | None] = mapped_column(Text)
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    # use_alter breaks the orders ↔ recurring_orders foreign-key cycle for create_all.
    recurring_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "recurring_orders.id",
            ondelete="RESTRICT",
            use_alter=True,
            name="fk_orders_recurring_id",
        )
    )
    needs_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)

    customer: Mapped["User"] = relationship(foreign_keys=[customer_id])
    items: Mapped[list[OrderItem]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    quotes: Mapped[list["Quote"]] = relationship(back_populates="order", lazy="selectin")
    history: Mapped[list[OrderStatusHistory]] = relationship(
        back_populates="order",
        lazy="selectin",
        order_by="OrderStatusHistory.id",
    )


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        UniqueConstraint("order_id", "product_id", name="uq_order_items_product"),
        CheckConstraint("quantity_milli > 0", name="ck_order_items_qty"),
        CheckConstraint(
            "purchase_price_minor_snapshot IS NULL OR purchase_price_minor_snapshot >= 0",
            name="ck_order_items_purchase",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    sku_snapshot: Mapped[str] = mapped_column(String(32), nullable=False)
    name_snapshot: Mapped[str] = mapped_column(String(300), nullable=False)
    unit_snapshot: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity_milli: Mapped[int] = mapped_column(nullable=False)
    purchase_price_minor_snapshot: Mapped[int | None] = mapped_column()

    order: Mapped[Order] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship()


class OrderStatusHistory(Base):
    __tablename__ = "order_status_history"
    __table_args__ = (
        CheckConstraint(
            "to_status IN ('new','quote_sent','delivery_scheduled','delivering','delivered','rejected')",
            name="ck_history_to_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False, index=True)
    from_status: Mapped[str | None] = mapped_column(String(32))
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    public_comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    order: Mapped[Order] = relationship(back_populates="history")


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"
    __table_args__ = (UniqueConstraint("user_id", "key", name="uq_idempotency_user_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    key: Mapped[str] = mapped_column(String(200), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
