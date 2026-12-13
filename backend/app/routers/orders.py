from fastapi import APIRouter, HTTPException, Query, Response
from fastapi.responses import JSONResponse

from app.deps import Db, IdempotencyKeyHeader, OptionalUser, VerifiedCustomer
from app.schemas.customer import EstimateIn, OrderCreate
from app.services.accounts import ensure_customer_account, open_session
from app.services.orders import (
    create_order,
    customer_order,
    estimate_order,
    list_customer_orders,
    serialize_order,
)
router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("/estimate")
def estimate(body: EstimateIn, db: Db):
    return estimate_order(db, body)


@router.post("")
def create(
    body: OrderCreate,
    response: Response,
    db: Db,
    user: OptionalUser,
    idempotency_key: IdempotencyKeyHeader,
):
    account_payload = None

    if user is not None and user.role == "admin":
        raise HTTPException(status_code=403, detail="Администратор не может отправлять клиентские заявки здесь")

    if user is not None and user.role == "customer":
        if not user.is_active:
            raise HTTPException(status_code=403, detail="Учётная запись отключена")
        if user.email_verified_at is None:
            raise HTTPException(status_code=403, detail="Подтвердите адрес электронной почты")
        customer = user
    else:
        if not body.email:
            raise HTTPException(status_code=400, detail="Укажите email для заявки и доступа в кабинет")
        customer, plain_password = ensure_customer_account(
            db,
            str(body.email),
            contact_name=body.contact_name,
            company=body.company,
            phone=body.phone,
        )
        if customer.role != "customer" or not customer.is_active:
            raise HTTPException(
                status_code=409,
                detail="Этот email уже занят служебной учётной записью. Укажите другой email.",
            )
        if plain_password is None:
            raise HTTPException(
                status_code=401,
                detail="Аккаунт с этим email уже есть. Войдите в кабинет, чтобы отправить заявку.",
            )
        account_payload = {
            "created": True,
            "email": customer.email_normalized,
            "password": plain_password,
        }

    order, created = create_order(
        db,
        customer=customer,
        actor=customer,
        source="web",
        payload=body,
        idempotency_key=idempotency_key,
    )
    content = serialize_order(order, admin=False)
    if account_payload:
        content["account"] = account_payload
    # JSONResponse replaces the injected Response, so cookies must be set on it.
    payload = JSONResponse(
        status_code=201 if created else 200,
        content=content,
    )
    if account_payload:
        open_session(db, customer, payload)
    return payload


@router.get("")
def list_orders(
    db: Db,
    user: VerifiedCustomer,
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
):
    rows, total = list_customer_orders(db, user, page, page_size)
    return {
        "items": [serialize_order(row, admin=False) for row in rows],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@router.get("/{order_id}")
def get_order(order_id: int, db: Db, user: VerifiedCustomer):
    order = customer_order(db, user, order_id)
    return serialize_order(order, admin=False)
