from datetime import date
from decimal import Decimal as D

from core.calculations import ExpenseLine, category_changes, compare, fmt_kes, percent_change, summarise

S, E = date(2025, 10, 1), date(2026, 9, 30)


def test_paid_season():
    s = summarise("2025/26", S, E, [400, 600], [ExpenseLine("Fertiliser", 20000), ExpenseLine("Labour", 10000), ExpenseLine("Fertiliser", 5000)], 80000)
    assert s.total_kg == D(1000)
    assert s.total_expenses == D(35000)
    assert s.expenses_by_category == {"Fertiliser": D(25000), "Labour": D(10000)}
    assert s.rate_per_kg == D(80)
    assert s.profit == D(45000)
    assert s.cost_per_kg == D(35)
    assert s.break_even_rate == D(35)
    assert s.margin_pct == D("56.25")
    assert s.status == "Profit"
    assert s.biggest_expense == ("Fertiliser", D(25000))


def test_loss():
    s = summarise("x", S, E, [100], [ExpenseLine("Other", 9000)], 5000)
    assert s.profit == D(-4000)
    assert s.status == "Loss"


def test_awaiting_payment_uses_estimate():
    s = summarise("x", S, E, [500], [ExpenseLine("Other", 10000)], None, reference_rate=D(70), reference_label="2024/25")
    assert s.status == "Awaiting payment"
    assert s.profit is None and s.rate_per_kg is None
    assert s.estimate_payment == D(35000)
    assert s.estimate_profit == D(25000)
    assert s.estimate_source == "2024/25"


def test_no_estimate_without_reference():
    s = summarise("x", S, E, [500], [], None)
    assert s.estimate_payment is None


def test_empty_season():
    s = summarise("x", S, E, [], [], None)
    assert s.total_kg == 0 and s.cost_per_kg is None and s.biggest_expense is None


def test_payment_without_deliveries():
    s = summarise("x", S, E, [], [], 1000)
    assert s.rate_per_kg is None and s.profit == D(1000) and s.notes


def test_decimal_precision():
    s = summarise("x", S, E, ["0.1", "0.2"], [], None)
    assert s.total_kg == D("0.3")


def test_compare_and_categories():
    a = summarise("a", S, E, [1000], [ExpenseLine("Fertiliser", 20000)], 82000)
    b = summarise("b", S, E, [1200], [ExpenseLine("Fertiliser", 34000)], 78000)
    c = compare(a, b)
    assert c["kg_change"] == D(200)
    assert c["rate_change"] == D(65) - D(82)
    assert c["profit_change"] == D(44000) - D(62000)
    assert category_changes(a, b) == {"Fertiliser": D(14000)}


def test_percent_change_edge_cases():
    assert percent_change(D(0), D(5)) is None
    assert percent_change(D(-100), D(-50)) == D(50)


def test_fmt():
    assert fmt_kes(D("-1234.5")) == "-KES 1,235"
    assert fmt_kes(None) == "—"
