"""Initial schema: seasons, deliveries, expense categories, expenses, payments.

Revision ID: 0001
Revises:
Create Date: 2026-11-28
"""
import uuid

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# Fixed namespace so default category IDs are identical in Aiven and in the
# laptop's offline cache (important for sync in step 7).
CATEGORY_NAMESPACE = uuid.UUID("6f1d2c1e-6a43-4c2b-9d4e-2f6b8a0c7e11")
DEFAULT_CATEGORIES = [
    "Fertiliser",
    "Labour (picking)",
    "Labour (pruning/weeding)",
    "Pesticides/Fungicides",
    "Transport",
    "Tools & Equipment",
    "Cooperative levies",
    "Other",
]


def _timestamps():
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "seasons",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("label", sa.String(50), nullable=False, unique=True),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("notes", sa.Text()),
        *_timestamps(),
        sa.CheckConstraint("end_date > start_date", name="ck_seasons_dates"),
    )

    # PostgreSQL only: no two seasons may have overlapping date ranges.
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "ALTER TABLE seasons ADD CONSTRAINT ex_seasons_no_overlap "
            "EXCLUDE USING gist (daterange(start_date, end_date, '[]') WITH &&)"
        )

    op.create_table(
        "expense_categories",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(60), nullable=False, unique=True),
        *_timestamps(),
    )

    op.create_table(
        "deliveries",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("season_id", sa.Uuid(), sa.ForeignKey("seasons.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("delivery_date", sa.Date(), nullable=False),
        sa.Column("kg", sa.Numeric(10, 2), nullable=False),
        sa.Column("receipt_no", sa.String(50)),
        sa.Column("notes", sa.Text()),
        *_timestamps(),
        sa.CheckConstraint("kg > 0", name="ck_deliveries_kg_positive"),
    )
    op.create_index("ix_deliveries_season_id", "deliveries", ["season_id"])

    op.create_table(
        "expenses",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("season_id", sa.Uuid(), sa.ForeignKey("seasons.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("expense_date", sa.Date(), nullable=False),
        sa.Column("category_id", sa.Uuid(), sa.ForeignKey("expense_categories.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("amount_kes", sa.Numeric(12, 2), nullable=False),
        *_timestamps(),
        sa.CheckConstraint("amount_kes > 0", name="ck_expenses_amount_positive"),
    )
    op.create_index("ix_expenses_season_id", "expenses", ["season_id"])

    op.create_table(
        "payments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("season_id", sa.Uuid(), sa.ForeignKey("seasons.id", ondelete="RESTRICT"), nullable=False, unique=True),
        sa.Column("payment_date", sa.Date(), nullable=False),
        sa.Column("amount_kes", sa.Numeric(12, 2), nullable=False),
        sa.Column("reference", sa.String(100)),
        sa.Column("notes", sa.Text()),
        *_timestamps(),
        sa.CheckConstraint("amount_kes > 0", name="ck_payments_amount_positive"),
    )

    categories = sa.table("expense_categories", sa.column("id", sa.Uuid()), sa.column("name", sa.String))
    op.bulk_insert(
        categories,
        [{"id": uuid.uuid5(CATEGORY_NAMESPACE, name), "name": name} for name in DEFAULT_CATEGORIES],
    )


def downgrade() -> None:
    op.drop_table("payments")
    op.drop_index("ix_expenses_season_id", table_name="expenses")
    op.drop_table("expenses")
    op.drop_index("ix_deliveries_season_id", table_name="deliveries")
    op.drop_table("deliveries")
    op.drop_table("expense_categories")
    op.drop_table("seasons")
