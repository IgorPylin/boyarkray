from fastapi import APIRouter

from app.deps import CurrentUser, Db
from app.schemas.customer import ProfilePatch
from app.services.users import serialize_user
from app.utils import utcnow

router = APIRouter(prefix="/me", tags=["me"])


@router.get("")
def get_me(user: CurrentUser):
    return serialize_user(user)


@router.patch("")
def patch_me(body: ProfilePatch, user: CurrentUser, db: Db):
    data = body.model_dump(exclude_unset=True)
    for field in ("contact_name", "company", "phone", "inn", "default_address"):
        if field in data:
            setattr(user, field, data[field])
    user.updated_at = utcnow()
    db.flush()
    return serialize_user(user)
