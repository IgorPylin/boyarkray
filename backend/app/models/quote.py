from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, UTCDateTime
from app.utils import utcnow


class Quote(Base):
    __tablename__ = "quotes"
    __table_args__ = (
        UniqueConstraint("order_id", "revision", name="uq_quotes_revision"),
        CheckConstraint("state IN ('draft','sent','superseded')", name="ck_quotes_state"),
        CheckConstraint("revision >= 1", name="ck_quotes_revision"),
        CheckConstraint("delivery_minor >= 0", name="ck_quotes_delivery"),
        CheckConstraint("total_minor >= 0", name="ck_quotes_total"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False, index=True)
    revision: Mapped[int] = mapped_column(nullable=False)
    state: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    delivery_minor: Mapped[int] = mapped_column(nullable=False, default=0)
    total_minor: Mapped[int] = mapped_column(nullable=False)
    valid_until: Mapped[date] = mapped_column(nullable=False)
    terms: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    accepted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    acceptance_channel: Mapped[str | None] = mapped_column(String(20))

    order: Mapped["Order"] = relationship(back_populates="quotes")
    items: Mapped[list[QuoteItem]] = relationship(
        back_populates="quote",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class QuoteItem(Base):
    __tablename__ = "quote_items"
    __table_args__ = (
        CheckConstraint("quantity_milli > 0", name="ck_quote_items_qty"),
        CheckConstraint("sale_price_minor >= 0", name="ck_quote_items_price"),
        CheckConstraint("line_total_minor >= 0", name="ck_quote_items_total"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    quote_id: Mapped[int] = mapped_column(ForeignKey("quotes.id", ondelete="RESTRICT"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    name_snapshot: Mapped[str] = mapped_column(String(300), nullable=False)
    unit_snapshot: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity_milli: Mapped[int] = mapped_column(nullable=False)
    sale_price_minor: Mapped[int] = mapped_column(nullable=False)
    line_total_minor: Mapped[int] = mapped_column(nullable=False)

    quote: Mapped[Quote] = relationship(back_populates="items")
