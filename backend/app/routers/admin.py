"""Admin API. Purchase prices and internal notes stay in these serializers."""

from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.deps import AdminUser, Db, IdempotencyKeyHeader
from app.models import Category, Order, PriceRequest, Product, Quote, RecurringItem, RecurringOrder, User
from app.schemas.admin import (
    AdminCustomerCreate,
    AdminCustomerPatch,
    AdminOrderCreate,
    AdminOrderPatch,
    CategoryIn,
    CategoryPatch,
    PriceRequestPatch,
    ProductIn,
    ProductPatch,
    QuoteAccept,
    QuoteCreate,
    QuoteSend,
    RecurringAdminPatch,
    SettingsPatch,
    StatusChange,
)
from app.services.catalog import (
    ensure_unit_rules,
    list_categories,
    paginate,
    save_product_image,
    serialize_admin_product,
    serialize_category,
)
from app.services.email import notify_invite
from app.services.orders import (
    admin_patch_order,
    change_status,
    create_order,
    explain_quantity,
    list_admin_orders,
    load_products,
    require_order,
    serialize_order,
)
from app.services.quotes import accept_quote, create_quote, send_quote
from app.services.recurring import apply_admin_state, serialize_recurring, weekdays_to_mask
from app.services.seed import normalize_email
from app.services.settings_store import admin_settings, set_setting
from app.services.users import issue_token, serialize_user
from app.utils import isoformat_utc, moscow_today, utcnow

router = APIRouter(prefix="/admin", tags=["admin"])


def _page(rows, total, page, page_size):
    return {"items": rows, "total": total, "page": page, "page_size": page_size}


@router.get("/summary")
def summary(db: Db, _: AdminUser):
    today = moscow_today()
    horizon = today + timedelta(days=2)
    return {
        "new_orders": db.scalar(select(func.count()).select_from(Order).where(Order.status == "new")) or 0,
        "new_price_requests": db.scalar(
            select(func.count()).select_from(PriceRequest).where(PriceRequest.state == "new")
        )
        or 0,
        "upcoming_deliveries": db.scalar(
            select(func.count())
            .select_from(Order)
            .where(
                Order.status == "delivery_scheduled",
                Order.scheduled_delivery_date >= today,
                Order.scheduled_delivery_date <= horizon,
            )
        )
        or 0,
        "needs_review": db.scalar(
            select(func.count())
            .select_from(Order)
            .where(Order.needs_review.is_(True), Order.status.notin_(["delivered", "rejected"]))
        )
        or 0,
    }


@router.get("/customers")
def list_customers(
    db: Db,
    _: AdminUser,
    q: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
):
    stmt = select(User).where(User.role == "customer")
    if q and q.strip():
        from app.utils import like_pattern
        from sqlalchemy import func as sa_func
        from sqlalchemy import or_

        pattern = like_pattern(q.strip())
        stmt = stmt.where(
            or_(
                User.email_normalized.like(pattern, escape="\\"),
                sa_func.py_lower(User.company).like(pattern, escape="\\"),
                sa_func.py_lower(User.contact_name).like(pattern, escape="\\"),
                sa_func.py_lower(User.phone).like(pattern, escape="\\"),
            )
        )
    stmt = stmt.order_by(User.created_at.desc())
    rows, total = paginate(db, stmt, page, page_size)
    return _page([serialize_user(row) for row in rows], total, page, page_size)


@router.post("/customers", status_code=201)
def create_customer(body: AdminCustomerCreate, db: Db, _: AdminUser):
    email = normalize_email(str(body.email))
    if db.scalar(select(User.id).where(User.email_normalized == email)):
        raise HTTPException(status_code=409, detail="Пользователь с таким email уже зарегистрирован")
    user = User(
        email_normalized=email,
        password_hash=None,
        role="customer",
        is_active=True,
        contact_name=body.contact_name,
        company=body.company,
        phone=body.phone,
        inn=body.inn,
        default_address=body.default_address,
    )
    db.add(user)
    db.flush()
    return serialize_user(user)


@router.get("/customers/{user_id}")
def get_customer(user_id: int, db: Db, _: AdminUser):
    user = _customer(db, user_id)
    return serialize_user(user)


@router.patch("/customers/{user_id}")
def patch_customer(user_id: int, body: AdminCustomerPatch, db: Db, admin: AdminUser):
    user = _customer(db, user_id)
    data = body.model_dump(exclude_unset=True)
    if data.get("is_active") is False and user.id == admin.id:
        raise HTTPException(status_code=400, detail="Нельзя отключить собственную учётную запись")
    for field in ("contact_name", "company", "phone", "inn", "default_address", "is_active"):
        if field in data:
            setattr(user, field, data[field])
    if data.get("email_verified") is True and user.email_verified_at is None:
        user.email_verified_at = utcnow()
    elif data.get("email_verified") is False:
        raise HTTPException(status_code=400, detail="Снять подтверждение email нельзя")
    user.updated_at = utcnow()
    db.flush()
    return serialize_user(user)


@router.post("/customers/{user_id}/invite")
def invite_customer(user_id: int, db: Db, _: AdminUser):
    user = _customer(db, user_id)
    if user.role != "customer":
        raise HTTPException(status_code=400, detail="Приглашение доступно только клиенту")
    token = issue_token(db, user, "invite", timedelta(days=7))
    notify_invite(user.email_normalized, token)
    return {"ok": True, "detail": "Приглашение подготовлено"}


@router.get("/orders")
def list_orders(
    db: Db,
    _: AdminUser,
    q: str | None = None,
    status: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    needs_review: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
):
    rows, total = list_admin_orders(
        db,
        page=page,
        page_size=page_size,
        q=q,
        status=status,
        date_from=date_from,
        date_to=date_to,
        needs_review=needs_review,
    )
    return _page([serialize_order(row, admin=True) for row in rows], total, page, page_size)


@router.post("/orders", status_code=201)
def create_admin_order(body: AdminOrderCreate, db: Db, admin: AdminUser, idempotency_key: IdempotencyKeyHeader):
    customer = _customer(db, body.customer_id)
    order, created = create_order(
        db,
        customer=customer,
        actor=admin,
        source="admin",
        payload=body,
        idempotency_key=idempotency_key,
    )
    from fastapi.responses import JSONResponse

    return JSONResponse(status_code=201 if created else 200, content=serialize_order(order, admin=True))


@router.get("/orders/{order_id}")
def get_order(order_id: int, db: Db, _: AdminUser):
    return serialize_order(require_order(db, order_id), admin=True)


@router.patch("/orders/{order_id}")
def patch_order(order_id: int, body: AdminOrderPatch, db: Db, _: AdminUser):
    order = require_order(db, order_id)
    admin_patch_order(db, order, body)
    return serialize_order(order, admin=True)


@router.post("/orders/{order_id}/status")
def order_status(order_id: int, body: StatusChange, db: Db, admin: AdminUser):
    order = require_order(db, order_id)
    change_status(db, order, admin, body)
    return serialize_order(order, admin=True)


@router.post("/orders/{order_id}/quotes", status_code=201)
def post_quote(order_id: int, body: QuoteCreate, db: Db, _: AdminUser):
    order = require_order(db, order_id)
    create_quote(db, order, body)
    return serialize_order(order, admin=True)


@router.post("/orders/{order_id}/quotes/{quote_id}/send")
def post_send_quote(order_id: int, quote_id: int, body: QuoteSend, db: Db, admin: AdminUser):
    order = require_order(db, order_id)
    quote = _quote(db, order, quote_id)
    send_quote(db, order, quote, admin, body.version)
    return serialize_order(order, admin=True)


@router.post("/orders/{order_id}/quotes/{quote_id}/accept")
def post_accept_quote(order_id: int, quote_id: int, body: QuoteAccept, db: Db, _: AdminUser):
    order = require_order(db, order_id)
    quote = _quote(db, order, quote_id)
    accept_quote(db, order, quote, body)
    return serialize_order(order, admin=True)


@router.get("/categories")
def admin_categories(db: Db, _: AdminUser):
    rows = list_categories(db, include_inactive=True)
    return {"items": [serialize_category(row) for row in rows]}


@router.post("/categories", status_code=201)
def create_category(body: CategoryIn, db: Db, _: AdminUser):
    if db.scalar(select(Category.id).where(Category.slug == body.slug)):
        raise HTTPException(status_code=409, detail="Такой slug уже занят")
    category = Category(name=body.name, slug=body.slug, sort_order=body.sort_order, is_active=body.is_active)
    db.add(category)
    db.flush()
    return serialize_category(category)


@router.patch("/categories/{category_id}")
def patch_category(category_id: int, body: CategoryPatch, db: Db, _: AdminUser):
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Категория не найдена")
    data = body.model_dump(exclude_unset=True)
    if "slug" in data and data["slug"]:
        taken = db.scalar(select(Category.id).where(Category.slug == data["slug"], Category.id != category.id))
        if taken:
            raise HTTPException(status_code=409, detail="Такой slug уже занят")
    for field, value in data.items():
        setattr(category, field, value)
    db.flush()
    return serialize_category(category)


@router.get("/products")
def admin_products(
    db: Db,
    _: AdminUser,
    q: str | None = None,
    category: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    from sqlalchemy import or_

    from app.utils import like_pattern

    from sqlalchemy.orm import contains_eager

    stmt = (
        select(Product)
        .join(Category, Product.category_id == Category.id)
        .options(contains_eager(Product.category))
    )
    if category:
        stmt = stmt.where(Category.slug == category)
    if q and q.strip():
        pattern = like_pattern(q.strip())
        stmt = stmt.where(
            or_(
                func.py_lower(Product.name).like(pattern, escape="\\"),
                func.py_lower(Product.sku).like(pattern, escape="\\"),
                func.py_lower(Product.source_name).like(pattern, escape="\\"),
            )
        )
    stmt = stmt.order_by(Category.sort_order, Product.sort_order, Product.id)
    rows, total = paginate(db, stmt, page, page_size)
    return _page([serialize_admin_product(row) for row in rows], total, page, page_size)


@router.post("/products", status_code=201)
def create_product(body: ProductIn, db: Db, _: AdminUser):
    category = db.get(Category, body.category_id)
    if category is None:
        raise HTTPException(status_code=400, detail="Категория не найдена")
    ensure_unit_rules(body.unit, body.min_qty_milli, body.step_qty_milli)
    product = Product(
        category_id=body.category_id,
        sku=body.sku,
        name=body.name,
        source_name=body.source_name,
        description=body.description,
        unit=body.unit,
        min_qty_milli=body.min_qty_milli,
        step_qty_milli=body.step_qty_milli,
        purchase_price_minor=body.purchase_price_minor,
        sale_price_minor=body.sale_price_minor,
        is_active=body.is_active,
        sort_order=body.sort_order,
    )
    db.add(product)
    try:
        db.flush()
    except IntegrityError as exc:
        raise HTTPException(status_code=409, detail="SKU уже существует") from exc
    return serialize_admin_product(product)


@router.get("/products/{product_id}")
def get_product(product_id: int, db: Db, _: AdminUser):
    return serialize_admin_product(_product(db, product_id))


@router.patch("/products/{product_id}")
def patch_product(product_id: int, body: ProductPatch, db: Db, _: AdminUser):
    product = _product(db, product_id)
    data = body.model_dump(exclude_unset=True)
    if "category_id" in data:
        if db.get(Category, data["category_id"]) is None:
            raise HTTPException(status_code=400, detail="Категория не найдена")
    unit = data["unit"] if "unit" in data else product.unit
    min_qty = data["min_qty_milli"] if "min_qty_milli" in data else product.min_qty_milli
    step_qty = data["step_qty_milli"] if "step_qty_milli" in data else product.step_qty_milli
    ensure_unit_rules(unit, min_qty, step_qty)
    for field, value in data.items():
        setattr(product, field, value)
    product.updated_at = utcnow()
    try:
        db.flush()
    except IntegrityError as exc:
        raise HTTPException(status_code=409, detail="SKU уже существует") from exc
    return serialize_admin_product(product)


@router.post("/products/{product_id}/image")
def upload_image(product_id: int, db: Db, _: AdminUser, file: UploadFile = File(...)):
    product = _product(db, product_id)
    data = file.file.read(5 * 1024 * 1024 + 1)
    save_product_image(product, data)
    product.updated_at = utcnow()
    db.flush()
    return serialize_admin_product(product)


@router.get("/price-requests")
def list_price_requests(
    db: Db,
    _: AdminUser,
    state: str | None = None,
    q: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
):
    from sqlalchemy import or_

    from app.utils import like_pattern

    stmt = select(PriceRequest)
    if state:
        if state not in {"new", "sent"}:
            raise HTTPException(status_code=400, detail="Неизвестный статус")
        stmt = stmt.where(PriceRequest.state == state)
    if q and q.strip():
        pattern = like_pattern(q.strip())
        stmt = stmt.where(
            or_(
                func.py_lower(PriceRequest.email).like(pattern, escape="\\"),
                func.py_lower(PriceRequest.name).like(pattern, escape="\\"),
                func.py_lower(PriceRequest.company).like(pattern, escape="\\"),
                func.py_lower(PriceRequest.phone).like(pattern, escape="\\"),
            )
        )
    stmt = stmt.order_by(PriceRequest.created_at.desc())
    rows, total = paginate(db, stmt, page, page_size)
    return _page([_price_request(row) for row in rows], total, page, page_size)


@router.get("/price-requests/{request_id}")
def get_price_request(request_id: int, db: Db, _: AdminUser):
    row = db.get(PriceRequest, request_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Запрос прайса не найден")
    return _price_request(row)


@router.patch("/price-requests/{request_id}")
def patch_price_request(request_id: int, body: PriceRequestPatch, db: Db, _: AdminUser):
    row = db.get(PriceRequest, request_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Запрос прайса не найден")
    data = body.model_dump(exclude_unset=True)
    if "admin_note" in data:
        row.admin_note = data["admin_note"]
    if data.get("state") == "sent":
        row.state = "sent"
        if row.sent_at is None:
            row.sent_at = utcnow()
    db.flush()
    return _price_request(row)


@router.get("/settings")
def get_settings_admin(db: Db, _: AdminUser):
    return admin_settings(db)


@router.patch("/settings")
def patch_settings(body: SettingsPatch, db: Db, _: AdminUser):
    for key, value in body.model_dump(exclude_unset=True).items():
        set_setting(db, key, value)
    db.flush()
    return admin_settings(db)


@router.get("/recurring-orders")
def list_recurring(db: Db, _: AdminUser, state: str | None = None):
    stmt = select(RecurringOrder).order_by(RecurringOrder.id.desc())
    if state:
        stmt = stmt.where(RecurringOrder.state == state)
    rows = db.scalars(stmt).unique().all()
    return {"items": [serialize_recurring(row, admin=True) for row in rows]}


@router.patch("/recurring-orders/{recurring_id}")
def patch_recurring(recurring_id: int, body: RecurringAdminPatch, db: Db, _: AdminUser):
    row = db.get(RecurringOrder, recurring_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Расписание не найдено")
    if row.state == "stopped" and body.model_fields_set & {"address", "weekdays", "end_date", "items", "clear_end_date"}:
        raise HTTPException(status_code=409, detail="Остановленное расписание нельзя изменить")
    data = body.model_dump(exclude_unset=True)
    if "address" in data and data["address"]:
        row.address = data["address"]
    if "weekdays" in data and data["weekdays"] is not None:
        row.weekdays_mask = weekdays_to_mask(data["weekdays"])
    if body.clear_end_date:
        row.end_date = None
    elif "end_date" in data:
        if data["end_date"] and data["end_date"] < row.start_date:
            raise HTTPException(status_code=400, detail="Дата окончания раньше начала расписания")
        row.end_date = data["end_date"]
    if "items" in data and data["items"] is not None:
        _replace_schedule_items(db, row, body.items or [])
    if "state" in data and data["state"]:
        apply_admin_state(row, data["state"])
    row.updated_at = utcnow()
    db.flush()
    return serialize_recurring(row, admin=True)


def _customer(db, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None or user.role != "customer":
        raise HTTPException(status_code=404, detail="Клиент не найден")
    return user


def _product(db, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")
    return product


def _quote(db, order: Order, quote_id: int) -> Quote:
    quote = db.get(Quote, quote_id)
    if quote is None or quote.order_id != order.id:
        raise HTTPException(status_code=404, detail="Коммерческое предложение не найдено")
    return quote


def _price_request(row: PriceRequest) -> dict:
    return {
        "id": row.id,
        "customer_id": row.customer_id,
        "email": row.email,
        "name": row.name,
        "company": row.company,
        "phone": row.phone,
        "state": row.state,
        "consent_at": isoformat_utc(row.consent_at),
        "created_at": isoformat_utc(row.created_at),
        "sent_at": isoformat_utc(row.sent_at),
        "admin_note": row.admin_note,
    }


def _replace_schedule_items(db, row: RecurringOrder, items) -> None:
    by_id = load_products(db, items)
    for item in items:
        product = by_id[item.product_id]
        if product.unit is None or product.min_qty_milli is None or product.step_qty_milli is None:
            raise HTTPException(
                status_code=400,
                detail=f"Для товара «{product.name}» не подтверждена единица измерения",
            )
        if product.is_active:
            error = explain_quantity(product, item.quantity_milli)
            if error:
                raise HTTPException(status_code=400, detail=error)
    row.items.clear()
    db.flush()
    for item in items:
        product = by_id[item.product_id]
        row.items.append(
            RecurringItem(
                product_id=product.id,
                quantity_milli=item.quantity_milli,
                unit_snapshot=product.unit or "",
            )
        )
