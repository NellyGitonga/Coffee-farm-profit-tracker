"""Database tables for the coffee profit tracker.

Primary keys are UUIDs (not auto-increment integers) so that records created
offline on the laptop (step 7) can be synced to Aiven without ID clashes.
Every table has created_at / updated_at so sync can tell which copy is newer.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class Season(TimestampMixin, Base):
    __tablename__ = "seasons"
    __table_args__ = (
        CheckConstraint("end_date > start_date", name="ck_seasons_dates"),
    )
    # Non-overlapping seasons are also enforced in PostgreSQL by an EXCLUDE
    # constraint created in the migration (not expressible portably here).

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    label: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    deliveries: Mapped[list["Delivery"]] = relationship(back_populates="season")
    expenses: Mapped[list["Expense"]] = relationship(back_populates="season")
    payment: Mapped["Payment | None"] = relationship(back_populates="season")


class Delivery(TimestampMixin, Base):
    __tablename__ = "deliveries"
    __table_args__ = (CheckConstraint("kg > 0", name="ck_deliveries_kg_positive"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    season_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("seasons.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    delivery_date: Mapped[date] = mapped_column(Date, nullable=False)
    kg: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    receipt_no: Mapped[str | None] = mapped_column(String(50))
    notes: Mapped[str | None] = mapped_column(Text)

    season: Mapped[Season] = relationship(back_populates="deliveries")


class ExpenseCategory(TimestampMixin, Base):
    __tablename__ = "expense_categories"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)

    expenses: Mapped[list["Expense"]] = relationship(back_populates="category")


class Expense(TimestampMixin, Base):
    __tablename__ = "expenses"
    __table_args__ = (
        CheckConstraint("amount_kes > 0", name="ck_expenses_amount_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    season_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("seasons.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("expense_categories.id", ondelete="RESTRICT"), nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text)
    amount_kes: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    season: Mapped[Season] = relationship(back_populates="expenses")
    category: Mapped[ExpenseCategory] = relationship(back_populates="expenses")


class Payment(TimestampMixin, Base):
    """The single annual lump-sum payment from the cooperative for a season."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount_kes > 0", name="ck_payments_amount_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # unique=True enforces ONE payment per season at the database level.
    season_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("seasons.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    payment_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount_kes: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    reference: Mapped[str | None] = mapped_column(String(100))
    notes: Mapped[str | None] = mapped_column(Text)

    season: Mapped[Season] = relationship(back_populates="payment")


# Default expense categories are seeded by migrations/versions/0001_initial_schema.py.


class Deletion(Base):
    """Tombstone: records that a row was deleted, so offline sync (step 7)
    removes it on the other side instead of copying it back."""

    __tablename__ = "deletions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    table_name: Mapped[str] = mapped_column(String(50), nullable=False)
    row_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    deleted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
