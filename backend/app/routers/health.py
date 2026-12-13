from fastapi import APIRouter
from sqlalchemy import text

from app.deps import Db

router = APIRouter(tags=["health"])


@router.get("/health")
def health(db: Db):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
