"""make tryon_jobs.product_id nullable for custom garments

Revision ID: 0002_tryon_product_id_nullable
Revises: 0001_initial
Create Date: 2026-12-15

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002_tryon_product_id_nullable"
down_revision: Union[str, Sequence[str], None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("tryon_jobs", schema=None) as batch_op:
        batch_op.alter_column(
            "product_id",
            existing_type=sa.Integer(),
            nullable=True,
        )


def downgrade() -> None:
    with op.batch_alter_table("tryon_jobs", schema=None) as batch_op:
        batch_op.alter_column(
            "product_id",
            existing_type=sa.Integer(),
            nullable=False,
        )
