from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, UTCDateTime
from app.utils import utcnow


class RecurringOrder(Base):
    __tablename__ = "recurring_orders"
    __table_args__ = (
        CheckConstraint(
            "state IN ('pending','active','paused','stopped')",
            name="ck_recurring_state",
        ),
        CheckConstraint("weekdays_mask >= 1 AND weekdays_mask <= 127", name="ck_recurring_mask"),
        Index("ix_recurring_state_next", "state", "next_delivery_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    first_order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    state: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    address: Mapped[str] = mapped_column(Text, nullable=False)
    contact_snapshot: Mapped[str] = mapped_column(Text, nullable=False)
    weekdays_mask: Mapped[int] = mapped_column(nullable=False)
    start_date: Mapped[date] = mapped_column(nullable=False)
    end_date: Mapped[date | None] = mapped_column()
    next_delivery_date: Mapped[date | None] = mapped_column()
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)

    items: Mapped[list[RecurringItem]] = relationship(
        back_populates="recurring",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class RecurringItem(Base):
    __tablename__ = "recurring_items"
    __table_args__ = (
        UniqueConstraint("recurring_id", "product_id", name="uq_recurring_items_product"),
        CheckConstraint("quantity_milli > 0", name="ck_recurring_items_qty"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    recurring_id: Mapped[int] = mapped_column(
        ForeignKey("recurring_orders.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    quantity_milli: Mapped[int] = mapped_column(nullable=False)
    unit_snapshot: Mapped[str] = mapped_column(String(32), nullable=False)

    recurring: Mapped[RecurringOrder] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship()
