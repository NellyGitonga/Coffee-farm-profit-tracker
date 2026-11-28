"""Render every page with sample data and check nothing errors."""

from datetime import date, timedelta
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from core import services as sv

ROOT = Path(__file__).resolve().parent.parent


def app(path):
    return AppTest.from_file(str(ROOT / path), default_timeout=30)

PAGES = ["views/dashboard.py", "views/deliveries.py", "views/expenses.py", "views/payment.py",
         "views/seasons.py", "views/report.py", "views/compare.py", "views/beanhelp.py"]


@pytest.fixture()
def sample(db, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    start = date.today() - timedelta(days=60)
    cur = sv.create_season("Current", start, start + timedelta(days=364))
    old = sv.create_season("Last year", start - timedelta(days=365), start - timedelta(days=1))
    cats = {c.name: c.id for c in sv.list_categories()}
    sv.add_delivery(old.id, start - timedelta(days=200), 1000, "A1")
    sv.add_expense(old.id, start - timedelta(days=250), cats["Fertiliser"], 20000)
    sv.save_payment(old.id, start + timedelta(days=5), 82000)
    sv.add_delivery(cur.id, start + timedelta(days=10), 600, "B1")
    sv.add_expense(cur.id, start + timedelta(days=3), cats["Fertiliser"], 34000)
    sv.add_expense(cur.id, start + timedelta(days=4), cats["Transport"], 3000)
    return cur


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(sample, page):
    at = app("app.py")
    at.session_state["logged_in"] = True
    at.run()
    at.switch_page(page).run()
    assert not at.exception, [e.message for e in at.exception]


def test_empty_database_prompts_for_season(db):
    at = app("app.py")
    at.session_state["logged_in"] = True
    at.run()
    assert not at.exception, [e.message for e in at.exception]
    assert any("first season" in i.value for i in at.info)


def test_add_delivery_through_the_form(sample):
    at = app("app.py")
    at.session_state["logged_in"] = True
    at.run()
    at.switch_page("views/deliveries.py").run()
    at.number_input[0].set_value(250.0)
    at.text_input[0].set_value("B2")
    at.button[0].click().run()
    assert not at.exception
    assert any("Saved 250.0 kg" in s.value for s in at.success)
    assert sum(d.kg for d in sv.list_deliveries(sample.id)) == 850


def test_login_required_without_password(db, monkeypatch):
    monkeypatch.setattr("core.auth.get_password_hash", lambda: None)
    at = app("app.py").run()
    assert not at.exception
    assert any("No password" in e.value for e in at.error)


def test_login_with_password(db, monkeypatch):
    from core.auth import hash_password
    h = hash_password("coffee-farm-1", iterations=1000)
    monkeypatch.setattr("core.auth.get_password_hash", lambda: h)
    at = app("app.py").run()
    at.text_input[0].set_value("wrong")
    at.button[0].click().run()
    assert any("Wrong password" in e.value for e in at.error)
    at.text_input[0].set_value("coffee-farm-1")
    at.button[0].click().run()
    assert at.session_state["logged_in"] is True
    assert not at.exception
