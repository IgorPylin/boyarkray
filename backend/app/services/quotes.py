"""Immutable quote revisions. Sending a quote moves the order to quote_sent."""

from __future__ import annotations

import logging

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Order, OrderStatusHistory, Quote, QuoteItem, User
from app.schemas.admin import QuoteAccept, QuoteCreate
from app.services.email import notify_customer_quote
from app.services.orders import _bump
from app.utils import line_total_minor, utcnow

logger = logging.getLogger("boyarskiy.quotes")


def create_quote(db: Session, order: Order, body: QuoteCreate) -> Quote:
    _bump(order, body.version)
    if order.needs_review:
        raise HTTPException(status_code=409, detail="Заявка требует проверки состава")
    if order.status not in {"new", "quote_sent"}:
        raise HTTPException(status_code=409, detail="КП нельзя создать в текущем статусе")
    by_product = {item.product_id: item for item in order.items}
    incoming = {item.product_id: item for item in body.items}
    if set(by_product) != set(incoming):
        raise HTTPException(
            status_code=400,
            detail="Цены нужно указать для всех позиций заявки и только для них",
        )
    goods = 0
    lines: list[QuoteItem] = []
    for product_id, order_item in by_product.items():
        price = incoming[product_id].sale_price_minor
        line_total = line_total_minor(price, order_item.quantity_milli)
        goods += line_total
        lines.append(
            QuoteItem(
                product_id=product_id,
                name_snapshot=order_item.name_snapshot,
                unit_snapshot=order_item.unit_snapshot,
                quantity_milli=order_item.quantity_milli,
                sale_price_minor=price,
                line_total_minor=line_total,
            )
        )
    for quote in order.quotes:
        if quote.state == "draft":
            quote.state = "superseded"
    revision = 1 + max((quote.revision for quote in order.quotes), default=0)
    quote = Quote(
        order_id=order.id,
        revision=revision,
        state="draft",
        delivery_minor=body.delivery_minor,
        total_minor=goods + body.delivery_minor,
        valid_until=body.valid_until,
        terms=body.terms,
    )
    for line in lines:
        quote.items.append(line)
    order.quotes.append(quote)
    db.flush()
    return quote


def send_quote(db: Session, order: Order, quote: Quote, actor: User, version: int) -> Quote:
    _bump(order, version)
    if quote.order_id != order.id:
        raise HTTPException(status_code=404, detail="Коммерческое предложение не найдено")
    if order.needs_review:
        raise HTTPException(status_code=409, detail="Заявка требует проверки состава")
    if order.status not in {"new", "quote_sent"}:
        raise HTTPException(status_code=409, detail="Нельзя отправить КП в текущем статусе")
    if quote.state != "draft":
        raise HTTPException(status_code=409, detail="Можно отправить только черновик КП")
    now = utcnow()
    for other in order.quotes:
        if other.id != quote.id and other.state in {"draft", "sent"}:
            other.state = "superseded"
    quote.state = "sent"
    quote.sent_at = now
    previous = order.status
    order.status = "quote_sent"
    if previous != "quote_sent":
        db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=previous,
                to_status="quote_sent",
                actor_id=actor.id,
                public_comment="Коммерческое предложение отправлено",
            )
        )
    db.flush()
    try:
        notify_customer_quote(order.email_snapshot, order.number, quote.total_minor)
    except Exception:
        logger.exception("quote email failed number=%s", order.number)
    return quote


def accept_quote(db: Session, order: Order, quote: Quote, body: QuoteAccept) -> Quote:
    if order.version != body.version:
        raise HTTPException(status_code=409, detail="Заказ был изменён, обновите страницу")
    if quote.order_id != order.id:
        raise HTTPException(status_code=404, detail="Коммерческое предложение не найдено")
    if quote.state != "sent":
        raise HTTPException(status_code=409, detail="Принять можно только отправленное КП")
    if order.status != "quote_sent":
        raise HTTPException(
            status_code=409,
            detail="Согласие фиксируется после отправки КП и до планирования доставки",
        )
    if quote.accepted_at is not None:
        return quote
    _bump(order, body.version)
    quote.accepted_at = utcnow()
    quote.acceptance_channel = body.channel
    db.flush()
    return quote
