"""Customer and admin orders. Prices are never taken from the client."""

from __future__ import annotations

import json
import logging
from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import IdempotencyKey, Order, OrderItem, OrderStatusHistory, Product, RecurringItem, RecurringOrder, User
from app.schemas.admin import AdminOrderPatch, StatusChange
from app.schemas.customer import EstimateIn, OrderCreate, OrderItemIn
from app.services.catalog import paginate
from app.services.email import notify_admin_new_order, notify_customer_status
from app.services.recurring import next_matching_on_or_after, weekdays_to_mask
from app.services.settings_store import public_prices_enabled
from app.utils import canonical_hash, isoformat_utc, like_pattern, line_total_minor, moscow_today, utcnow

logger = logging.getLogger("boyarskiy.orders")

TRANSITIONS: dict[str, set[str]] = {
    "new": {"quote_sent", "rejected"},
    "quote_sent": {"delivery_scheduled", "rejected"},
    "delivery_scheduled": {"delivering", "rejected"},
    "delivering": {"delivered"},
    "delivered": set(),
    "rejected": set(),
}

MUTABLE_STATUSES = {"new"}


def explain_quantity(product: Product, quantity_milli: int) -> str | None:
    if not product.is_active or not product.category.is_active:
        return f"Товар «{product.name}» недоступен"
    if product.unit is None or product.min_qty_milli is None or product.step_qty_milli is None:
        return f"Для товара «{product.name}» не подтверждена единица измерения"
    if quantity_milli < product.min_qty_milli:
        shown = product.min_qty_milli / 1000
        return f"Минимальное количество для «{product.name}» — {shown:g} {product.unit}"
    if (quantity_milli - product.min_qty_milli) % product.step_qty_milli != 0:
        return f"Количество «{product.name}» не совпадает с шагом заказа"
    return None


def load_products(db: Session, items: list[OrderItemIn]) -> dict[int, Product]:
    ids = [item.product_id for item in items]
    if len(ids) != len(set(ids)):
        raise HTTPException(status_code=400, detail="Один и тот же товар указан несколько раз")
    products = db.scalars(select(Product).where(Product.id.in_(ids))).unique().all()
    by_id = {product.id: product for product in products}
    if len(by_id) != len(ids):
        raise HTTPException(status_code=400, detail="Некоторые позиции не найдены в каталоге")
    return by_id


def next_order_number(db: Session, day: date) -> str:
    prefix = f"BK-{day.strftime('%Y%m%d')}-"
    last = db.scalar(
        select(Order.number).where(Order.number.like(f"{prefix}%")).order_by(Order.number.desc()).limit(1)
    )
    seq = 1
    if last:
        try:
            seq = int(last.rsplit("-", 1)[1]) + 1
        except ValueError:
            seq = 1
    return f"{prefix}{seq:04d}"


def estimate_order(db: Session, payload: EstimateIn) -> dict:
    enabled = public_prices_enabled(db)
    by_id = load_products(db, payload.items)
    lines = []
    known = 0
    known_any = False
    missing_price = False
    blocked = False
    for item in payload.items:
        product = by_id[item.product_id]
        error = explain_quantity(product, item.quantity_milli)
        if error:
            blocked = True
        line = {
            "product_id": product.id,
            "sku": product.sku,
            "name": product.name,
            "unit": product.unit,
            "quantity_milli": item.quantity_milli,
            "orderable": error is None,
            "error": error,
            "line_total_minor": None,
        }
        if enabled:
            line["sale_price_minor"] = product.sale_price_minor
            if product.sale_price_minor is None:
                missing_price = True
            elif error is None:
                total = line_total_minor(product.sale_price_minor, item.quantity_milli)
                line["line_total_minor"] = total
                known += total
                known_any = True
        lines.append(line)
    if not enabled:
        return {
            "currency": "RUB",
            "public_prices_enabled": False,
            "lines": lines,
            "known_subtotal_minor": None,
            "total_minor": None,
            "complete": False,
            "message": "Стоимость будет рассчитана после обработки заявки",
        }
    complete = known_any and not missing_price and not blocked
    return {
        "currency": "RUB",
        "public_prices_enabled": True,
        "lines": lines,
        "known_subtotal_minor": known if known_any else None,
        "total_minor": known if complete else None,
        "complete": complete,
        "message": None if complete else "Полная стоимость пока не определена: не у всех позиций есть цена",
    }


def create_order(
    db: Session,
    *,
    customer: User,
    actor: User,
    source: str,
    payload: OrderCreate,
    idempotency_key: str | None,
) -> tuple[Order, bool]:
    if source == "web" and customer.email_verified_at is None:
        raise HTTPException(status_code=403, detail="Подтвердите адрес электронной почты")
    if customer.role != "customer" or not customer.is_active:
        raise HTTPException(status_code=400, detail="Клиент не найден или отключён")
    body = payload.model_dump(mode="json")
    request_hash = canonical_hash(body)
    if idempotency_key:
        existing = db.scalar(
            select(IdempotencyKey).where(
                IdempotencyKey.user_id == actor.id,
                IdempotencyKey.key == idempotency_key,
            )
        )
        if existing is not None:
            if existing.request_hash != request_hash:
                raise HTTPException(
                    status_code=409,
                    detail="Этот Idempotency-Key уже использован с другими данными",
                )
            order = db.get(Order, existing.order_id)
            if order is None:
                raise HTTPException(status_code=409, detail="Ключ идемпотентности повреждён")
            return order, False

    by_id = load_products(db, payload.items)
    for item in payload.items:
        error = explain_quantity(by_id[item.product_id], item.quantity_milli)
        if error:
            raise HTTPException(status_code=400, detail=error)
    if payload.requested_delivery_date < moscow_today():
        raise HTTPException(status_code=400, detail="Дата доставки не может быть в прошлом")

    order = Order(
        number=next_order_number(db, moscow_today()),
        customer_id=customer.id,
        created_by_id=actor.id,
        source=source,
        status="new",
        version=1,
        company_snapshot=payload.company,
        contact_name_snapshot=payload.contact_name,
        email_snapshot=customer.email_normalized,
        phone_snapshot=payload.phone,
        address=payload.address,
        requested_delivery_date=payload.requested_delivery_date,
        requested_window=payload.requested_window,
        customer_comment=payload.comment,
        needs_review=False,
    )
    db.add(order)
    db.flush()
    for item in payload.items:
        product = by_id[item.product_id]
        order.items.append(
            OrderItem(
                product_id=product.id,
                sku_snapshot=product.sku,
                name_snapshot=product.name,
                unit_snapshot=product.unit or "",
                quantity_milli=item.quantity_milli,
                purchase_price_minor_snapshot=product.purchase_price_minor,
            )
        )
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=None,
            to_status="new",
            actor_id=actor.id,
            public_comment="Заявка создана",
        )
    )
    if payload.recurrence is not None:
        _attach_recurring(db, order, payload)
    if idempotency_key:
        db.add(
            IdempotencyKey(
                user_id=actor.id,
                key=idempotency_key,
                request_hash=request_hash,
                order_id=order.id,
            )
        )
    _fill_blank_profile(customer, payload)
    db.flush()
    try:
        notify_admin_new_order(
            order.number,
            order.company_snapshot,
            order.requested_delivery_date.isoformat(),
            order.needs_review,
        )
    except Exception:
        logger.exception("order email failed number=%s", order.number)
    return order, True


def _attach_recurring(db: Session, order: Order, payload: OrderCreate) -> None:
    assert payload.recurrence is not None
    contact = {
        "company": order.company_snapshot,
        "contact_name": order.contact_name_snapshot,
        "phone": order.phone_snapshot,
        "email": order.email_snapshot,
        "requested_window": order.requested_window,
    }
    recurring = RecurringOrder(
        customer_id=order.customer_id,
        first_order_id=order.id,
        state="pending",
        address=order.address,
        contact_snapshot=json.dumps(contact, ensure_ascii=False),
        weekdays_mask=weekdays_to_mask(payload.recurrence.weekdays),
        start_date=order.requested_delivery_date,
        end_date=payload.recurrence.end_date,
    )
    db.add(recurring)
    db.flush()
    for item in order.items:
        db.add(
            RecurringItem(
                recurring_id=recurring.id,
                product_id=item.product_id,
                quantity_milli=item.quantity_milli,
                unit_snapshot=item.unit_snapshot,
            )
        )
    recurring.next_delivery_date = next_matching_on_or_after(
        recurring,
        order.requested_delivery_date + timedelta(days=1),
    )
    order.recurring_id = recurring.id


def _fill_blank_profile(customer: User, payload: OrderCreate) -> None:
    if not customer.contact_name:
        customer.contact_name = payload.contact_name
    if not customer.company:
        customer.company = payload.company
    if not customer.phone:
        customer.phone = payload.phone
    if not customer.default_address:
        customer.default_address = payload.address
    customer.updated_at = utcnow()


def customer_order(db: Session, user: User, order_id: int) -> Order:
    order = db.get(Order, order_id)
    if order is None or order.customer_id != user.id:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    return order


def require_order(db: Session, order_id: int) -> Order:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Заказ не найден")
    return order


def list_customer_orders(db: Session, user: User, page: int, page_size: int):
    stmt = select(Order).where(Order.customer_id == user.id).order_by(Order.created_at.desc(), Order.id.desc())
    return paginate(db, stmt, page, page_size)


def list_admin_orders(
    db: Session,
    *,
    page: int,
    page_size: int,
    q: str | None,
    status: str | None,
    date_from: date | None,
    date_to: date | None,
    needs_review: bool | None,
):
    if status and status not in TRANSITIONS:
        raise HTTPException(status_code=400, detail="Неизвестный статус")
    stmt = select(Order)
    if status:
        stmt = stmt.where(Order.status == status)
    if needs_review is not None:
        stmt = stmt.where(Order.needs_review.is_(needs_review))
    if date_from:
        stmt = stmt.where(Order.requested_delivery_date >= date_from)
    if date_to:
        stmt = stmt.where(Order.requested_delivery_date <= date_to)
    if q and q.strip():
        pattern = like_pattern(q.strip())
        user_ids = select(User.id).where(
            or_(
                User.email_normalized.like(pattern, escape="\\"),
                func_lower_like(User.company, pattern),
                func_lower_like(User.contact_name, pattern),
            )
        )
        stmt = stmt.where(
            or_(
                func_lower_like(Order.number, pattern),
                func_lower_like(Order.company_snapshot, pattern),
                func_lower_like(Order.contact_name_snapshot, pattern),
                Order.customer_id.in_(user_ids),
            )
        )
    stmt = stmt.order_by(Order.created_at.desc(), Order.id.desc())
    return paginate(db, stmt, page, page_size)


def func_lower_like(column, pattern):
    from sqlalchemy import func

    return func.py_lower(column).like(pattern, escape="\\")


def latest_sent_quote(order: Order):
    sent = [quote for quote in order.quotes if quote.state == "sent"]
    if not sent:
        return None
    return max(sent, key=lambda quote: quote.revision)


def customer_total(order: Order) -> int | None:
    quote = latest_sent_quote(order)
    return None if quote is None else quote.total_minor


def serialize_order(order: Order, *, admin: bool) -> dict:
    data = {
        "id": order.id,
        "number": order.number,
        "status": order.status,
        "version": order.version,
        "source": order.source,
        "currency": "RUB",
        "company": order.company_snapshot,
        "contact_name": order.contact_name_snapshot,
        "email": order.email_snapshot,
        "phone": order.phone_snapshot,
        "address": order.address,
        "requested_delivery_date": order.requested_delivery_date.isoformat(),
        "requested_window": order.requested_window,
        "scheduled_delivery_date": (
            order.scheduled_delivery_date.isoformat() if order.scheduled_delivery_date else None
        ),
        "scheduled_window": order.scheduled_window,
        "customer_comment": order.customer_comment,
        "rejection_reason": order.rejection_reason,
        "needs_review": order.needs_review,
        "recurring_id": order.recurring_id,
        "total_minor": customer_total(order),
        "created_at": isoformat_utc(order.created_at),
        "updated_at": isoformat_utc(order.updated_at),
        "items": [],
        "quotes": [],
        "history": [],
    }
    for item in order.items:
        row = {
            "id": item.id,
            "product_id": item.product_id,
            "sku": item.sku_snapshot,
            "name": item.name_snapshot,
            "unit": item.unit_snapshot,
            "quantity_milli": item.quantity_milli,
        }
        if admin:
            row["purchase_price_minor_snapshot"] = item.purchase_price_minor_snapshot
        data["items"].append(row)
    for quote in sorted(order.quotes, key=lambda row: row.revision):
        if not admin and quote.state == "draft":
            continue
        quote_row = {
            "id": quote.id,
            "revision": quote.revision,
            "state": quote.state,
            "delivery_minor": quote.delivery_minor,
            "total_minor": quote.total_minor,
            "valid_until": quote.valid_until.isoformat(),
            "terms": quote.terms,
            "sent_at": isoformat_utc(quote.sent_at),
            "accepted_at": isoformat_utc(quote.accepted_at),
            "items": [
                {
                    "product_id": line.product_id,
                    "name": line.name_snapshot,
                    "unit": line.unit_snapshot,
                    "quantity_milli": line.quantity_milli,
                    "sale_price_minor": line.sale_price_minor,
                    "line_total_minor": line.line_total_minor,
                }
                for line in quote.items
            ],
        }
        if admin:
            quote_row["acceptance_channel"] = quote.acceptance_channel
        data["quotes"].append(quote_row)
    for entry in order.history:
        history_row = {
            "id": entry.id,
            "from_status": entry.from_status,
            "to_status": entry.to_status,
            "public_comment": entry.public_comment,
            "created_at": isoformat_utc(entry.created_at),
        }
        if admin:
            history_row["actor_id"] = entry.actor_id
        data["history"].append(history_row)
    if admin:
        data["customer_id"] = order.customer_id
        data["created_by_id"] = order.created_by_id
        data["admin_note"] = order.admin_note
    return data


def _bump(order: Order, expected: int) -> None:
    if order.version != expected:
        raise HTTPException(status_code=409, detail="Заказ был изменён, обновите страницу")
    order.version = expected + 1
    order.updated_at = utcnow()


def change_status(db: Session, order: Order, actor: User, body: StatusChange) -> Order:
    _bump(order, body.version)
    allowed = TRANSITIONS.get(order.status, set())
    if body.status not in allowed:
        raise HTTPException(status_code=409, detail="Недопустимый переход статуса")
    if order.needs_review and body.status != "rejected":
        raise HTTPException(status_code=409, detail="Заявка требует проверки состава")
    if body.status == "rejected" and not body.comment:
        raise HTTPException(status_code=400, detail="Укажите причину отклонения")
    if body.status == "quote_sent" and latest_sent_quote(order) is None:
        raise HTTPException(status_code=400, detail="Сначала отправьте коммерческое предложение")
    if body.status == "delivery_scheduled":
        if body.scheduled_delivery_date is None:
            raise HTTPException(status_code=400, detail="Укажите согласованную дату доставки")
        if body.scheduled_delivery_date < moscow_today():
            raise HTTPException(status_code=400, detail="Согласованная дата не может быть в прошлом")
        quote = latest_sent_quote(order)
        if quote is None:
            raise HTTPException(status_code=400, detail="Нет действующего коммерческого предложения")
        if quote.accepted_at is None:
            raise HTTPException(status_code=400, detail="Сначала зафиксируйте согласие клиента с КП")
        if quote.valid_until < moscow_today():
            raise HTTPException(status_code=400, detail="Срок действия КП истёк")
        order.scheduled_delivery_date = body.scheduled_delivery_date
        order.scheduled_window = body.scheduled_window
    previous = order.status
    order.status = body.status
    if body.status == "rejected":
        order.rejection_reason = body.comment
    db.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=previous,
            to_status=body.status,
            actor_id=actor.id,
            public_comment=body.comment,
        )
    )
    db.flush()
    try:
        notify_customer_status(order.email_snapshot, order.number, order.status)
    except Exception:
        logger.exception("status email failed number=%s", order.number)
    return order


def admin_patch_order(db: Session, order: Order, body: AdminOrderPatch) -> Order:
    _bump(order, body.version)
    fields = body.model_fields_set
    composition = fields & {
        "address",
        "requested_delivery_date",
        "requested_window",
        "contact_name",
        "phone",
        "company",
        "customer_comment",
        "items",
        "needs_review",
    }
    if composition and order.status not in MUTABLE_STATUSES:
        raise HTTPException(status_code=409, detail="Состав заявки уже нельзя изменить")
    if any(quote.state == "sent" for quote in order.quotes) and "items" in fields:
        raise HTTPException(status_code=409, detail="После отправки КП состав меняется новой заявкой")
    if "admin_note" in fields:
        order.admin_note = body.admin_note
    if "address" in fields and body.address:
        order.address = body.address
    if "requested_delivery_date" in fields and body.requested_delivery_date:
        order.requested_delivery_date = body.requested_delivery_date
    if "requested_window" in fields:
        order.requested_window = body.requested_window
    if "contact_name" in fields and body.contact_name:
        order.contact_name_snapshot = body.contact_name
    if "phone" in fields and body.phone:
        order.phone_snapshot = body.phone
    if "company" in fields and body.company:
        order.company_snapshot = body.company
    if "customer_comment" in fields:
        order.customer_comment = body.customer_comment
    if "items" in fields and body.items is not None:
        _replace_items(db, order, body.items)
        for quote in order.quotes:
            if quote.state == "draft":
                quote.state = "superseded"
    if "needs_review" in fields and body.needs_review is not None:
        if body.needs_review is False and _items_need_review(db, order):
            raise HTTPException(status_code=400, detail="В составе есть недоступные позиции")
        order.needs_review = body.needs_review
    elif "items" in fields:
        order.needs_review = _items_need_review(db, order)
    db.flush()
    return order


def _replace_items(db: Session, order: Order, items: list[OrderItemIn]) -> None:
    by_id = load_products(db, items)
    for item in items:
        error = explain_quantity(by_id[item.product_id], item.quantity_milli)
        if error:
            raise HTTPException(status_code=400, detail=error)
    order.items.clear()
    db.flush()
    for item in items:
        product = by_id[item.product_id]
        order.items.append(
            OrderItem(
                product_id=product.id,
                sku_snapshot=product.sku,
                name_snapshot=product.name,
                unit_snapshot=product.unit or "",
                quantity_milli=item.quantity_milli,
                purchase_price_minor_snapshot=product.purchase_price_minor,
            )
        )


def _items_need_review(db: Session, order: Order) -> bool:
    for item in order.items:
        product = db.get(Product, item.product_id)
        if product is None or not product.is_active or not product.unit or product.unit != item.unit_snapshot:
            return True
    return False
