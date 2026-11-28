"""Reading and writing records. Pages call these; they never touch the ORM directly.

Every write validates first and raises ValidationError with a message that can
be shown to the farmer as-is.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from core.db import get_session
from core.models import Deletion, Delivery, Expense, ExpenseCategory, Payment, Season


class ValidationError(ValueError):
    """A problem with what the farmer entered."""


def _integrity_message(exc: IntegrityError) -> str:
    text = str(exc.orig).lower()
    if "ex_seasons_no_overlap" in text:
        return "These dates overlap another season."
    if "seasons_label" in text or ("unique" in text and "label" in text):
        return "A season with this name already exists."
    if "payments_season_id" in text or ("unique" in text and "season_id" in text):
        return "This season already has its payment recorded."
    if "expense_categories_name" in text or ("unique" in text and "name" in text):
        return "That category already exists."
    if "foreign key" in text or "restrict" in text:
        return "This record is still in use, so it can't be deleted."
    if "check" in text:
        return "Amounts and kilograms must be greater than zero."
    return "The record could not be saved. Please check what you entered."


def _tombstone(session, table: str, row_id: uuid.UUID) -> None:
    session.add(Deletion(table_name=table, row_id=row_id))


# ---------------------------------------------------------------- seasons


def list_seasons() -> list[Season]:
    """Newest season first."""
    with get_session() as s:
        return list(s.scalars(select(Season).order_by(Season.start_date.desc())))


def get_season(season_id: uuid.UUID) -> Season | None:
    with get_session() as s:
        return s.get(Season, season_id)


def season_for_date(d: date) -> Season | None:
    with get_session() as s:
        return s.scalar(
            select(Season).where(Season.start_date <= d, Season.end_date >= d)
        )


def current_season(today: date | None = None) -> Season | None:
    """The season containing today; otherwise the most recent one."""
    today = today or date.today()
    season = season_for_date(today)
    if season:
        return season
    seasons = list_seasons()
    return seasons[0] if seasons else None


def past_season_count() -> int:
    """Seasons that had already ended when they were entered (back-filled)."""
    return sum(1 for x in list_seasons() if x.end_date < x.created_at.date())


def _check_season(label: str, start: date, end: date, ignore_id: uuid.UUID | None = None) -> str:
    label = (label or "").strip()
    if not label:
        raise ValidationError("Give the season a name, for example 2025/26.")
    if end <= start:
        raise ValidationError("The end date must be after the start date.")
    for other in list_seasons():
        if other.id == ignore_id:
            continue
        if other.label.lower() == label.lower():
            raise ValidationError(f"A season called {other.label} already exists.")
        if start <= other.end_date and end >= other.start_date:
            raise ValidationError(
                f"These dates overlap season {other.label} "
                f"({other.start_date:%d %b %Y} to {other.end_date:%d %b %Y})."
            )
    return label


def create_season(label: str, start: date, end: date, notes: str = "") -> Season:
    label = _check_season(label, start, end)
    if end < date.today() and past_season_count() >= 1:
        raise ValidationError(
            "You can add only one past season. Records start from the current season."
        )
    season = Season(label=label, start_date=start, end_date=end, notes=notes.strip() or None)
    try:
        with get_session() as s:
            s.add(season)
    except IntegrityError as exc:
        raise ValidationError(_integrity_message(exc)) from exc
    return season


def update_season(season_id: uuid.UUID, label: str, start: date, end: date, notes: str = "") -> None:
    label = _check_season(label, start, end, ignore_id=season_id)
    with get_session() as s:
        outside = s.scalar(
            select(func.count()).select_from(Delivery).where(
                Delivery.season_id == season_id,
                (Delivery.delivery_date < start) | (Delivery.delivery_date > end),
            )
        )
    if outside:
        raise ValidationError(
            f"{outside} delivery record(s) would fall outside the new dates. "
            "Move or fix them first."
        )
    try:
        with get_session() as s:
            season = s.get(Season, season_id)
            season.label, season.start_date, season.end_date = label, start, end
            season.notes = notes.strip() or None
    except IntegrityError as exc:
        raise ValidationError(_integrity_message(exc)) from exc


def delete_season(season_id: uuid.UUID) -> None:
    with get_session() as s:
        used = (
            s.scalar(select(func.count()).select_from(Delivery).where(Delivery.season_id == season_id))
            + s.scalar(select(func.count()).select_from(Expense).where(Expense.season_id == season_id))
            + s.scalar(select(func.count()).select_from(Payment).where(Payment.season_id == season_id))
        )
    if used:
        raise ValidationError(
            "This season has deliveries, expenses or a payment. Delete those first."
        )
    with get_session() as s:
        s.delete(s.get(Season, season_id))
        _tombstone(s, "seasons", season_id)


# ---------------------------------------------------------------- deliveries


def list_deliveries(season_id: uuid.UUID) -> list[Delivery]:
    with get_session() as s:
        return list(
            s.scalars(
                select(Delivery)
                .where(Delivery.season_id == season_id)
                .order_by(Delivery.delivery_date.desc(), Delivery.created_at.desc())
            )
        )


def _check_delivery(season_id: uuid.UUID, d: date, kg: float) -> Season:
    season = get_season(season_id)
    if season is None:
        raise ValidationError("Choose a season.")
    if not season.start_date <= d <= season.end_date:
        raise ValidationError(
            f"The date must be inside season {season.label} "
            f"({season.start_date:%d %b %Y} to {season.end_date:%d %b %Y})."
        )
    if kg is None or kg <= 0:
        raise ValidationError("Kilograms must be greater than zero.")
    return season


def add_delivery(season_id, d: date, kg: float, receipt_no: str = "", notes: str = "") -> None:
    _check_delivery(season_id, d, kg)
    with get_session() as s:
        s.add(Delivery(
            season_id=season_id, delivery_date=d, kg=Decimal(str(kg)),
            receipt_no=receipt_no.strip() or None, notes=notes.strip() or None,
        ))


def update_delivery(delivery_id, season_id, d: date, kg: float, receipt_no: str = "", notes: str = "") -> None:
    _check_delivery(season_id, d, kg)
    with get_session() as s:
        row = s.get(Delivery, delivery_id)
        row.season_id, row.delivery_date, row.kg = season_id, d, Decimal(str(kg))
        row.receipt_no, row.notes = receipt_no.strip() or None, notes.strip() or None


def delete_delivery(delivery_id) -> None:
    with get_session() as s:
        s.delete(s.get(Delivery, delivery_id))
        _tombstone(s, "deliveries", delivery_id)


# ---------------------------------------------------------------- categories


def list_categories() -> list[ExpenseCategory]:
    with get_session() as s:
        return list(s.scalars(select(ExpenseCategory).order_by(ExpenseCategory.name)))


def add_category(name: str) -> None:
    name = (name or "").strip()
    if not name:
        raise ValidationError("Type a category name.")
    if any(c.name.lower() == name.lower() for c in list_categories()):
        raise ValidationError("That category already exists.")
    with get_session() as s:
        s.add(ExpenseCategory(name=name))


def delete_category(category_id) -> None:
    with get_session() as s:
        used = s.scalar(select(func.count()).select_from(Expense).where(Expense.category_id == category_id))
    if used:
        raise ValidationError(f"This category is used by {used} expense(s), so it can't be deleted.")
    with get_session() as s:
        s.delete(s.get(ExpenseCategory, category_id))
        _tombstone(s, "expense_categories", category_id)


# ---------------------------------------------------------------- expenses


def list_expenses(season_id: uuid.UUID) -> list[Expense]:
    with get_session() as s:
        rows = s.scalars(
            select(Expense)
            .where(Expense.season_id == season_id)
            .order_by(Expense.expense_date.desc(), Expense.created_at.desc())
        )
        rows = list(rows)
        for r in rows:  # load category while the session is open
            _ = r.category.name
        return rows


def _check_expense(season_id, category_id, amount: float) -> None:
    if get_season(season_id) is None:
        raise ValidationError("Choose a season.")
    if category_id is None:
        raise ValidationError("Choose a category.")
    if amount is None or amount <= 0:
        raise ValidationError("The amount must be greater than zero.")


def add_expense(season_id, d: date, category_id, amount: float, description: str = "") -> None:
    _check_expense(season_id, category_id, amount)
    with get_session() as s:
        s.add(Expense(
            season_id=season_id, expense_date=d, category_id=category_id,
            amount_kes=Decimal(str(amount)), description=description.strip() or None,
        ))


def update_expense(expense_id, season_id, d: date, category_id, amount: float, description: str = "") -> None:
    _check_expense(season_id, category_id, amount)
    with get_session() as s:
        row = s.get(Expense, expense_id)
        row.season_id, row.expense_date, row.category_id = season_id, d, category_id
        row.amount_kes, row.description = Decimal(str(amount)), description.strip() or None


def delete_expense(expense_id) -> None:
    with get_session() as s:
        s.delete(s.get(Expense, expense_id))
        _tombstone(s, "expenses", expense_id)


# ---------------------------------------------------------------- payment


def get_payment(season_id: uuid.UUID) -> Payment | None:
    with get_session() as s:
        return s.scalar(select(Payment).where(Payment.season_id == season_id))


def save_payment(season_id, d: date, amount: float, reference: str = "", notes: str = "") -> None:
    """Create the season's single payment, or update it if it already exists."""
    if amount is None or amount <= 0:
        raise ValidationError("The amount must be greater than zero.")
    season = get_season(season_id)
    if season is None:
        raise ValidationError("Choose a season.")
    if d < season.start_date:
        raise ValidationError("The payment date can't be before the season started.")
    try:
        with get_session() as s:
            row = s.scalar(select(Payment).where(Payment.season_id == season_id))
            if row is None:
                row = Payment(season_id=season_id)
                s.add(row)
            row.payment_date, row.amount_kes = d, Decimal(str(amount))
            row.reference, row.notes = reference.strip() or None, notes.strip() or None
    except IntegrityError as exc:
        raise ValidationError(_integrity_message(exc)) from exc


def delete_payment(season_id) -> None:
    with get_session() as s:
        row = s.scalar(select(Payment).where(Payment.season_id == season_id))
        if row:
            _tombstone(s, "payments", row.id)
            s.delete(row)


# ---------------------------------------------------------------- summaries


def season_summaries() -> list:
    """SeasonSummary for every season, oldest first.

    Unpaid seasons get an estimate from the most recent earlier paid season.
    """
    from core.calculations import ExpenseLine, summarise

    with get_session() as s:
        seasons = list(s.scalars(select(Season).order_by(Season.start_date)))
        kgs: dict = {}
        for sid, kg in s.execute(select(Delivery.season_id, Delivery.kg)):
            kgs.setdefault(sid, []).append(kg)
        exps: dict = {}
        q = select(Expense.season_id, ExpenseCategory.name, Expense.amount_kes, Expense.expense_date).join(ExpenseCategory)
        for sid, cat, amt, d in s.execute(q):
            exps.setdefault(sid, []).append(ExpenseLine(cat, amt, d))
        pays = {sid: amt for sid, amt in s.execute(select(Payment.season_id, Payment.amount_kes))}

    out, last_rate, last_label = [], None, None
    for season in seasons:
        summary = summarise(
            season.label, season.start_date, season.end_date,
            kgs.get(season.id, []), exps.get(season.id, []), pays.get(season.id),
            reference_rate=last_rate, reference_label=last_label,
        )
        summary.season_id = season.id
        if summary.rate_per_kg is not None:
            last_rate, last_label = summary.rate_per_kg, season.label
        out.append(summary)
    return out


def season_summary(season_id):
    return next((x for x in season_summaries() if x.season_id == season_id), None)
