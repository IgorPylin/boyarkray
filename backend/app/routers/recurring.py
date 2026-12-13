from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.deps import Db, VerifiedCustomer
from app.models import RecurringOrder
from app.schemas.customer import RecurringStatePatch
from app.services.recurring import apply_customer_state, serialize_recurring

router = APIRouter(prefix="/recurring-orders", tags=["recurring"])


def _own(db, user, recurring_id: int) -> RecurringOrder:
    row = db.get(RecurringOrder, recurring_id)
    if row is None or row.customer_id != user.id:
        raise HTTPException(status_code=404, detail="Расписание не найдено")
    return row


@router.get("")
def list_recurring(db: Db, user: VerifiedCustomer):
    rows = db.scalars(
        select(RecurringOrder)
        .where(RecurringOrder.customer_id == user.id)
        .order_by(RecurringOrder.id.desc())
    ).unique().all()
    return {"items": [serialize_recurring(row) for row in rows]}


@router.patch("/{recurring_id}")
def patch_recurring(recurring_id: int, body: RecurringStatePatch, db: Db, user: VerifiedCustomer):
    row = _own(db, user, recurring_id)
    apply_customer_state(row, body.state)
    db.flush()
    return serialize_recurring(row)
