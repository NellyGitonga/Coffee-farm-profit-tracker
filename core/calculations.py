"""All the farm's financial maths. Pure functions: no database, no Streamlit.

Money is in KES and uses Decimal so totals never drift (e.g. 0.1 + 0.2).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable

ZERO = Decimal("0")


def _d(value) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


def round_kes(value: Decimal | None, places: int = 2) -> Decimal | None:
    if value is None:
        return None
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class ExpenseLine:
    category: str
    amount: Decimal
    expense_date: date | None = None


@dataclass
class SeasonSummary:
    label: str
    start_date: date
    end_date: date
    total_kg: Decimal
    delivery_count: int
    total_expenses: Decimal
    expenses_by_category: dict[str, Decimal]
    payment: Decimal | None  # None = not received yet

    # Derived; filled in by summarise()
    rate_per_kg: Decimal | None = None
    profit: Decimal | None = None
    cost_per_kg: Decimal | None = None
    margin_pct: Decimal | None = None
    break_even_rate: Decimal | None = None

    # Shown only while awaiting payment, based on another season's rate
    estimate_rate: Decimal | None = None
    estimate_payment: Decimal | None = None
    estimate_profit: Decimal | None = None
    estimate_source: str | None = None

    notes: list[str] = field(default_factory=list)

    @property
    def is_paid(self) -> bool:
        return self.payment is not None

    @property
    def status(self) -> str:
        if self.is_paid:
            return "Profit" if self.profit >= 0 else "Loss"
        return "Awaiting payment"

    @property
    def biggest_expense(self) -> tuple[str, Decimal] | None:
        if not self.expenses_by_category:
            return None
        return max(self.expenses_by_category.items(), key=lambda kv: kv[1])


def summarise(
    label: str,
    start_date: date,
    end_date: date,
    delivery_kgs: Iterable,
    expenses: Iterable[ExpenseLine],
    payment: Decimal | float | None,
    reference_rate: Decimal | None = None,
    reference_label: str | None = None,
) -> SeasonSummary:
    """Work out everything for one season.

    reference_rate: the KES/kg of an earlier paid season, used only to show a
    clearly-labelled estimate while this season's payment hasn't arrived.
    """
    kgs = [_d(k) for k in delivery_kgs]
    total_kg = sum(kgs, ZERO)

    by_cat: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for e in expenses:
        by_cat[e.category] += _d(e.amount)
    by_cat = dict(sorted(by_cat.items(), key=lambda kv: kv[1], reverse=True))
    total_exp = sum(by_cat.values(), ZERO)

    pay = None if payment is None else _d(payment)
    s = SeasonSummary(
        label=label, start_date=start_date, end_date=end_date,
        total_kg=total_kg, delivery_count=len(kgs),
        total_expenses=total_exp, expenses_by_category=by_cat, payment=pay,
    )

    if total_kg > 0:
        s.cost_per_kg = total_exp / total_kg
        s.break_even_rate = s.cost_per_kg  # KES/kg needed just to cover costs

    if pay is not None:
        s.profit = pay - total_exp
        if total_kg > 0:
            s.rate_per_kg = pay / total_kg
        else:
            s.notes.append("A payment is recorded but no deliveries, so there is no rate per kg.")
        if pay > 0:
            s.margin_pct = s.profit / pay * 100
    elif reference_rate is not None and total_kg > 0:
        s.estimate_rate = _d(reference_rate)
        s.estimate_payment = s.estimate_rate * total_kg
        s.estimate_profit = s.estimate_payment - total_exp
        s.estimate_source = reference_label

    return s


def percent_change(old: Decimal | None, new: Decimal | None) -> Decimal | None:
    """% change from old to new; None when it can't be computed."""
    if old is None or new is None or old == 0:
        return None
    return (new - old) / abs(old) * 100


def compare(previous: SeasonSummary, current: SeasonSummary) -> dict[str, Decimal | None]:
    """Changes between two seasons (current minus previous)."""
    def diff(a, b):
        return None if a is None or b is None else b - a

    return {
        "kg_change": diff(previous.total_kg, current.total_kg),
        "kg_change_pct": percent_change(previous.total_kg, current.total_kg),
        "rate_change": diff(previous.rate_per_kg, current.rate_per_kg),
        "rate_change_pct": percent_change(previous.rate_per_kg, current.rate_per_kg),
        "expenses_change": diff(previous.total_expenses, current.total_expenses),
        "expenses_change_pct": percent_change(previous.total_expenses, current.total_expenses),
        "profit_change": diff(previous.profit, current.profit),
        "profit_change_pct": percent_change(previous.profit, current.profit),
        "cost_per_kg_change": diff(previous.cost_per_kg, current.cost_per_kg),
    }


def category_changes(previous: SeasonSummary, current: SeasonSummary) -> dict[str, Decimal]:
    """Per-category expense change, largest movement first."""
    cats = set(previous.expenses_by_category) | set(current.expenses_by_category)
    out = {
        c: current.expenses_by_category.get(c, ZERO) - previous.expenses_by_category.get(c, ZERO)
        for c in cats
    }
    return dict(sorted(out.items(), key=lambda kv: abs(kv[1]), reverse=True))


def fmt_kes(value: Decimal | None, places: int = 0) -> str:
    if value is None:
        return "—"
    v = round_kes(_d(value), places)
    sign = "-" if v < 0 else ""
    return f"{sign}KES {abs(v):,.{places}f}"


def fmt_kg(value: Decimal | None) -> str:
    if value is None:
        return "—"
    return f"{_d(value):,.1f} kg"


def fmt_pct(value: Decimal | None) -> str:
    if value is None:
        return "—"
    return f"{_d(value):+.1f}%"
