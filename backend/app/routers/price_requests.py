from fastapi import APIRouter, Request, Response

from app.deps import Db, OptionalUser
from app.models import PriceRequest
from app.rate_limit import enforce_rate_limit
from app.schemas.public import PriceRequestIn
from app.services.accounts import ensure_customer_account, open_session
from app.services.email import notify_admin_price_request
from app.services.seed import normalize_email
from app.utils import utcnow

router = APIRouter(tags=["price-requests"])


@router.post("/price-requests", status_code=201)
def create_price_request(
    body: PriceRequestIn,
    request: Request,
    response: Response,
    db: Db,
    user: OptionalUser,
):
    enforce_rate_limit(request, "price-request", limit=10, window_seconds=3600)
    email = normalize_email(str(body.email))

    account_payload = None
    customer_id = user.id if user and user.role == "customer" else None
    if customer_id is None:
        customer, plain_password = ensure_customer_account(
            db,
            email,
            contact_name=body.name,
            company=body.company,
            phone=body.phone,
        )
        if customer.role == "customer" and customer.is_active:
            customer_id = customer.id
        if plain_password:
            open_session(db, customer, response)
            account_payload = {
                "created": True,
                "email": customer.email_normalized,
                "password": plain_password,
            }

    row = PriceRequest(
        customer_id=customer_id,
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
    payload = {
        "id": row.id,
        "state": row.state,
        "detail": "Запрос принят. Прайс отправим после обработки.",
    }
    if account_payload:
        payload["account"] = account_payload
    return payload
