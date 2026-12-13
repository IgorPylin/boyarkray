"""Initial schema.

MVP creates tables from SQLAlchemy metadata so the migration stays aligned
with the models. Startup also calls create_all, which is a no-op afterwards.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-13
"""

from alembic import op

from app.db import Base
import app.models  # noqa: F401

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
