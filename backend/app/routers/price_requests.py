from fastapi import APIRouter, Request

from app.deps import Db, OptionalUser
from app.models import PriceRequest
from app.rate_limit import enforce_rate_limit
from app.schemas.public import PriceRequestIn
from app.services.email import notify_admin_price_request
from app.services.seed import normalize_email
from app.utils import utcnow

router = APIRouter(tags=["price-requests"])


@router.post("/price-requests", status_code=201)
def create_price_request(body: PriceRequestIn, request: Request, db: Db, user: OptionalUser):
    enforce_rate_limit(request, "price-request", limit=10, window_seconds=3600)
    email = normalize_email(str(body.email))
    row = PriceRequest(
        customer_id=user.id if user and user.role == "customer" else None,
        email=email,
        name=body.name,
        company=body.company,
        phone=body.phone,
        state="new",
        consent_at=utcnow(),
    )
    db.add(row)
    db.flush()
    notify_admin_price_request(email, body.company, name=body.name, phone=body.phone)
    return {
        "id": row.id,
        "state": row.state,
        "detail": "Запрос принят. Прайс отправим после обработки.",
    }
