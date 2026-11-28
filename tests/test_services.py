from datetime import date, timedelta
from decimal import Decimal as D

import pytest

from core import services as sv
from core.services import ValidationError

# The current season: started 60 days ago, runs a year. Record dates are offsets from START.
START = date.today() - timedelta(days=60)
END = START + timedelta(days=364)


def day(n):
    return START + timedelta(days=n)


def _season(label="Current"):
    return sv.create_season(label, START, END)


def test_full_season_flow(db):
    s = _season()
    sv.add_delivery(s.id, day(10), 400, "R1")
    sv.add_delivery(s.id, day(40), 600)
    fert = next(c for c in sv.list_categories() if c.name == "Fertiliser")
    sv.add_expense(s.id, day(5), fert.id, 20000, "CAN")
    sv.save_payment(s.id, day(50), 80000)
    summ = sv.season_summary(s.id)
    assert summ.total_kg == D(1000) and summ.rate_per_kg == D(80) and summ.profit == D(60000)
    sv.save_payment(s.id, day(50), 90000)  # updates, never a second payment
    assert sv.get_payment(s.id).amount_kes == D(90000)


def test_overlap_and_duplicate_rejected(db):
    _season()
    with pytest.raises(ValidationError, match="overlap"):
        sv.create_season("X", END - timedelta(days=10), END + timedelta(days=300))
    with pytest.raises(ValidationError, match="already exists"):
        sv.create_season("Current", END + timedelta(days=1), END + timedelta(days=365))
    with pytest.raises(ValidationError, match="after the start"):
        sv.create_season("Y", END + timedelta(days=500), END + timedelta(days=400))


def test_only_one_past_season(db):
    _season()
    sv.create_season("Last year", START - timedelta(days=365), START - timedelta(days=1))
    with pytest.raises(ValidationError, match="only one past season"):
        sv.create_season("Two years ago", START - timedelta(days=730), START - timedelta(days=366))


def test_delivery_must_be_inside_season(db):
    s = _season()
    with pytest.raises(ValidationError, match="inside season"):
        sv.add_delivery(s.id, END + timedelta(days=1), 10)
    with pytest.raises(ValidationError, match="greater than zero"):
        sv.add_delivery(s.id, day(1), 0)


def test_season_with_records_cannot_be_deleted(db):
    s = _season()
    sv.add_delivery(s.id, day(3), 10)
    with pytest.raises(ValidationError, match="Delete those first"):
        sv.delete_season(s.id)
    sv.delete_delivery(sv.list_deliveries(s.id)[0].id)
    sv.delete_season(s.id)
    assert sv.list_seasons() == []


def test_estimate_uses_previous_paid_season(db):
    b = _season()
    a = sv.create_season("Last year", START - timedelta(days=365), START - timedelta(days=1))
    sv.add_delivery(a.id, START - timedelta(days=200), 1000)
    sv.save_payment(a.id, START + timedelta(days=5), 70000)
    sv.add_delivery(b.id, day(10), 500)
    summ = sv.season_summary(b.id)
    assert summ.status == "Awaiting payment"
    assert summ.estimate_payment == D(35000) and summ.estimate_source == "Last year"
    assert sv.current_season().id == b.id
