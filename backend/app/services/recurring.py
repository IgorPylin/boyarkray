"""Weekly schedules and the generator used by scripts/generate_recurring.py."""

from __future__ import annotations

import json
import logging
from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Order, OrderItem, OrderStatusHistory, Product, RecurringItem, RecurringOrder
from app.services.email import notify_admin_new_order
from app.services.settings_store import recurring_lead_days
from app.utils import isoformat_utc, moscow_today, utcnow

logger = logging.getLogger("boyarskiy.recurring")

CUSTOMER_TRANSITIONS = {
    "pending": {"stopped"},
    "active": {"paused", "stopped"},
    "paused": {"active", "stopped"},
    "stopped": set(),
}
ADMIN_TRANSITIONS = {
    "pending": {"active", "stopped"},
    "active": {"paused", "stopped"},
    "paused": {"active", "stopped"},
    "stopped": set(),
}


def weekdays_to_mask(days: list[int]) -> int:
    if not days:
        raise HTTPException(status_code=400, detail="Укажите дни недели")
    mask = 0
    for day in days:
        if day < 1 or day > 7:
            raise HTTPException(status_code=400, detail="День недели должен быть от 1 до 7")
        mask |= 1 << (day - 1)
    return mask


def mask_to_weekdays(mask: int) -> list[int]:
    return [day for day in range(1, 8) if mask & (1 << (day - 1))]


def matches(rec: RecurringOrder, day: date) -> bool:
    if day < rec.start_date:
        return False
    if rec.end_date and day > rec.end_date:
        return False
    return bool(rec.weekdays_mask & (1 << (day.isoweekday() - 1)))


def next_matching_on_or_after(rec: RecurringOrder, start: date) -> date | None:
    cursor = start
    for _ in range(21):
        if rec.end_date and cursor > rec.end_date:
            return None
        if matches(rec, cursor):
            return cursor
        cursor += timedelta(days=1)
    return None


def upcoming_dates(rec: RecurringOrder, *, today: date | None = None, count: int = 4) -> list[str]:
    if rec.state == "stopped":
        return []
    cursor = today or moscow_today()
    found: list[str] = []
    for _ in range(70):
        if len(found) >= count:
            break
        if rec.end_date and cursor > rec.end_date:
            break
        if matches(rec, cursor):
            found.append(cursor.isoformat())
        cursor += timedelta(days=1)
    return found


def serialize_recurring(rec: RecurringOrder, *, admin: bool = False) -> dict:
    contact = {}
    try:
        contact = json.loads(rec.contact_snapshot)
    except json.JSONDecodeError:
        contact = {}
    data = {
        "id": rec.id,
        "customer_id": rec.customer_id,
        "first_order_id": rec.first_order_id,
        "state": rec.state,
        "address": rec.address,
        "contact": contact,
        "weekdays": mask_to_weekdays(rec.weekdays_mask),
        "start_date": rec.start_date.isoformat(),
        "end_date": rec.end_date.isoformat() if rec.end_date else None,
        "next_delivery_date": rec.next_delivery_date.isoformat() if rec.next_delivery_date else None,
        "upcoming_dates": upcoming_dates(rec),
        "updated_at": isoformat_utc(rec.updated_at),
        "items": [
            {
                "id": item.id,
                "product_id": item.product_id,
                "quantity_milli": item.quantity_milli,
                "unit": item.unit_snapshot,
                "name": item.product.name if item.product else None,
                "sku": item.product.sku if item.product else None,
                "is_active": bool(item.product and item.product.is_active),
            }
            for item in rec.items
        ],
    }
    if not admin:
        data.pop("customer_id", None)
    return data


def apply_customer_state(rec: RecurringOrder, state: str) -> None:
    if state not in CUSTOMER_TRANSITIONS.get(rec.state, set()):
        raise HTTPException(status_code=409, detail="Недопустимое изменение расписания")
    rec.state = state
    rec.updated_at = utcnow()


def apply_admin_state(rec: RecurringOrder, state: str) -> None:
    if state not in ADMIN_TRANSITIONS.get(rec.state, set()):
        raise HTTPException(status_code=409, detail="Недопустимое изменение расписания")
    rec.state = state
    rec.updated_at = utcnow()


def _order_exists(db: Session, recurring_id: int, day: date) -> bool:
    found = db.scalar(
        select(Order.id).where(Order.recurring_id == recurring_id, Order.requested_delivery_date == day)
    )
    return found is not None


def _recompute_next(db: Session, rec: RecurringOrder, today: date, lead: int) -> date | None:
    cursor = today + timedelta(days=lead)
    for _ in range(28):
        if rec.end_date and cursor > rec.end_date:
            return None
        if matches(rec, cursor) and not _order_exists(db, rec.id, cursor):
            return cursor
        cursor += timedelta(days=1)
    return None


def generate_due_orders(db: Session, today: date | None = None) -> dict:
    """Create at most one order per active schedule for today+lead days.

    Missed dates are not backfilled. The first order's delivery date is never
    duplicated. UNIQUE(recurring_id, requested_delivery_date) is the hard stop.
    """
    today = today or moscow_today()
    lead = recurring_lead_days(db)
    target = today + timedelta(days=lead)
    created_ids: list[int] = []
    missed: list[int] = []
    schedules = db.scalars(select(RecurringOrder).where(RecurringOrder.state == "active")).unique().all()
    for rec in schedules:
        if rec.next_delivery_date and rec.next_delivery_date < today:
            logger.warning(
                "recurring %s missed delivery date %s; not backfilled",
                rec.id,
                rec.next_delivery_date.isoformat(),
            )
            missed.append(rec.id)
        if matches(rec, target):
            first = db.get(Order, rec.first_order_id)
            if first and first.requested_delivery_date == target:
                logger.info("recurring %s skips first order date %s", rec.id, target.isoformat())
            elif not _order_exists(db, rec.id, target):
                order = _spawn_order(db, rec, target, today)
                if order is not None:
                    created_ids.append(order.id)
        rec.next_delivery_date = _recompute_next(db, rec, today, lead)
        rec.updated_at = utcnow()
    return {"created_order_ids": created_ids, "missed_schedule_ids": missed}


def _spawn_order(db: Session, rec: RecurringOrder, target: date, today: date) -> Order | None:
    try:
        contact = json.loads(rec.contact_snapshot)
    except json.JSONDecodeError:
        logger.error("recurring %s has invalid contact snapshot", rec.id)
        return None
    needs_review = False
    prepared: list[tuple[RecurringItem, Product, bool]] = []
    for item in rec.items:
        product = db.get(Product, item.product_id)
        if product is None:
            needs_review = True
            continue
        bad = (not product.is_active) or (not product.unit) or product.unit != item.unit_snapshot
        if bad:
            needs_review = True
        prepared.append((item, product, bad))
    if not prepared:
        logger.error("recurring %s has no items", rec.id)
        return None
    from app.services.orders import next_order_number

    try:
        with db.begin_nested():
            order = Order(
                number=next_order_number(db, today),
                customer_id=rec.customer_id,
                created_by_id=None,
                source="recurring",
                status="new",
                version=1,
                company_snapshot=contact.get("company") or "—",
                contact_name_snapshot=contact.get("contact_name") or "—",
                email_snapshot=contact.get("email") or "",
                phone_snapshot=contact.get("phone") or "",
                address=rec.address,
                requested_delivery_date=target,
                requested_window=contact.get("requested_window"),
                customer_comment="Регулярная поставка по расписанию",
                recurring_id=rec.id,
                needs_review=needs_review,
            )
            db.add(order)
            db.flush()
            for item, product, _bad in prepared:
                db.add(
                    OrderItem(
                        order_id=order.id,
                        product_id=product.id,
                        sku_snapshot=product.sku,
                        name_snapshot=product.name,
                        unit_snapshot=item.unit_snapshot,
                        quantity_milli=item.quantity_milli,
                        purchase_price_minor_snapshot=product.purchase_price_minor,
                    )
                )
            db.add(
                OrderStatusHistory(
                    order_id=order.id,
                    from_status=None,
                    to_status="new",
                    actor_id=None,
                    public_comment="Заявка создана по регулярному расписанию",
                )
            )
            db.flush()
    except IntegrityError:
        logger.info("duplicate recurring order skipped recurring_id=%s date=%s", rec.id, target.isoformat())
        return None
    notify_admin_new_order(
        order.number,
        order.company_snapshot,
        target.isoformat(),
        needs_review,
    )
    return order
