import pandas as pd
import streamlit as st

from core import services
from core.calculations import compare, fmt_kes, fmt_kg, fmt_pct
from core.ui import season_picker, show_flash

season = season_picker()
st.title(f"☕ {season.label} at a glance")
st.caption(f"{season.start_date:%d %b %Y} → {season.end_date:%d %b %Y}")
show_flash()

summaries = services.season_summaries()
s = next(x for x in summaries if x.season_id == season.id)
idx = summaries.index(s)
prev = summaries[idx - 1] if idx > 0 else None
change = compare(prev, s) if prev else {}


def _delta(key, money=True):
    v = change.get(key)
    if v is None:
        return None
    return fmt_kes(v) if money else f"{v:+,.1f} kg"


# ---------------------------------------------------------------- headline
c1, c2, c3 = st.columns(3)
c1.metric("Coffee delivered", fmt_kg(s.total_kg), _delta("kg_change", money=False),
          help=f"{s.delivery_count} deliveries")
c2.metric("Money spent", fmt_kes(s.total_expenses), _delta("expenses_change"), delta_color="inverse")
if s.is_paid:
    c3.metric("Payment received", fmt_kes(s.payment))
else:
    c3.metric("Payment", "Awaiting")

if s.is_paid:
    box = st.success if s.profit >= 0 else st.error
    word = "profit" if s.profit >= 0 else "loss"
    box(f"### {fmt_kes(abs(s.profit))} {word}\n"
        f"Rate {fmt_kes(s.rate_per_kg, 2)}/kg · cost {fmt_kes(s.cost_per_kg, 2)}/kg · margin {fmt_pct(s.margin_pct).lstrip('+')}")
    if prev and prev.profit is not None:
        st.caption(f"Compared with {prev.label}: profit {fmt_kes(change['profit_change'])} "
                   f"({fmt_pct(change['profit_change_pct'])}).")
else:
    st.info("**Awaiting payment.** Profit will be worked out once the cooperative pays.")
    if s.estimate_payment is not None:
        word = "profit" if s.estimate_profit >= 0 else "loss"
        st.warning(
            f"**Estimate only:** at last paid season's rate ({s.estimate_source}: {fmt_kes(s.estimate_rate, 2)}/kg), "
            f"this season would bring about {fmt_kes(s.estimate_payment)}, a {word} of about {fmt_kes(abs(s.estimate_profit))}."
        )
    if s.break_even_rate is not None:
        st.caption(f"To cover costs so far, you need at least **{fmt_kes(s.break_even_rate, 2)} per kg**.")

# ---------------------------------------------------------------- expenses chart
st.subheader("Where the money went")
if s.expenses_by_category:
    df = pd.DataFrame({"Category": list(s.expenses_by_category),
                       "KES": [float(v) for v in s.expenses_by_category.values()]})
    st.bar_chart(df, x="Category", y="KES", horizontal=True, height=260)
    cat, amt = s.biggest_expense
    share = amt / s.total_expenses * 100
    st.caption(f"Biggest cost: **{cat}**, {fmt_kes(amt)} ({share:.0f}% of spending).")
else:
    st.caption("No expenses yet.")

st.divider()
q1, q2, q3 = st.columns(3)
q1.page_link("views/deliveries.py", label="Add delivery", icon="🚚")
q2.page_link("views/expenses.py", label="Add expense", icon="💸")
q3.page_link("views/payment.py", label="Record payment", icon="💰")
