from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from app.deps import Db, IdempotencyKeyHeader, VerifiedCustomer
from app.schemas.customer import EstimateIn, OrderCreate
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
def create(body: OrderCreate, db: Db, user: VerifiedCustomer, idempotency_key: IdempotencyKeyHeader):
    order, created = create_order(
        db,
        customer=user,
        actor=user,
        source="web",
        payload=body,
        idempotency_key=idempotency_key,
    )
    return JSONResponse(
        status_code=201 if created else 200,
        content=serialize_order(order, admin=False),
    )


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
