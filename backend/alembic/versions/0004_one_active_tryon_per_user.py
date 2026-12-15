"""enforce one active tryon job per user with partial unique index

Revision ID: 0004_one_active_tryon_per_user
Revises: 0003_tryon_job_timestamps
Create Date: 2026-12-15

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004_one_active_tryon_per_user"
down_revision: Union[str, Sequence[str], None] = "0003_tryon_job_timestamps"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_tryon_jobs_one_active_per_user",
        "tryon_jobs",
        ["user_id"],
        unique=True,
        sqlite_where=sa.text("status IN ('queued', 'running', 'pending')"),
        postgresql_where=sa.text("status IN ('queued', 'running', 'pending')"),
    )


def downgrade() -> None:
    op.drop_index("ix_tryon_jobs_one_active_per_user", table_name="tryon_jobs")
