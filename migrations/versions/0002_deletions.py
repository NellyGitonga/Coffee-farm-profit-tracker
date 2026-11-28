"""Deletion tombstones for offline sync.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-28
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "deletions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("table_name", sa.String(50), nullable=False),
        sa.Column("row_id", sa.Uuid(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_deletions_row_id", "deletions", ["row_id"])


def downgrade() -> None:
    op.drop_index("ix_deletions_row_id", table_name="deletions")
    op.drop_table("deletions")
