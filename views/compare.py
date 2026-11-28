import pandas as pd
import streamlit as st

from core import services
from core.calculations import category_changes, fmt_kes

st.title("📊 Compare seasons")

summaries = services.season_summaries()
if len(summaries) < 2:
    st.info("You need at least two seasons to compare. You can add one past season on the **Seasons** page.")
    st.page_link("views/seasons.py", label="Go to Seasons", icon="📅")
    st.stop()


def f(v):
    return None if v is None else float(v)


df = pd.DataFrame([{
    "Season": x.label,
    "Kg delivered": f(x.total_kg),
    "Payment (KES)": f(x.payment),
    "Rate per kg": f(x.rate_per_kg),
    "Expenses (KES)": f(x.total_expenses),
    "Cost per kg": f(x.cost_per_kg),
    "Profit (KES)": f(x.profit),
    "Margin %": f(x.margin_pct),
    "Status": x.status,
} for x in summaries])

st.dataframe(df, hide_index=True, use_container_width=True, column_config={
    c: st.column_config.NumberColumn(format="localized") for c in df.columns if c not in ("Season", "Status")
})
st.caption("Seasons still awaiting payment show blanks for payment, rate and profit.")

c1, c2 = st.columns(2)
with c1:
    st.markdown("**Kilograms delivered**")
    st.bar_chart(df, x="Season", y="Kg delivered", height=240)
with c2:
    st.markdown("**Rate vs cost per kg (KES)**")
    st.line_chart(df, x="Season", y=["Rate per kg", "Cost per kg"], height=240)

c3, c4 = st.columns(2)
with c3:
    st.markdown("**Payment vs expenses (KES)**")
    long = df.melt(id_vars="Season", value_vars=["Payment (KES)", "Expenses (KES)"], var_name="Type", value_name="KES")
    st.bar_chart(long, x="Season", y="KES", color="Type", stack=False, height=240)
with c4:
    st.markdown("**Profit (KES)**")
    st.bar_chart(df, x="Season", y="Profit (KES)", height=240)

st.subheader("What changed in spending")
labels = [x.label for x in summaries]
a, b = st.columns(2)
first = a.selectbox("From", labels, index=len(labels) - 2)
second = b.selectbox("To", labels, index=len(labels) - 1)
s1, s2 = summaries[labels.index(first)], summaries[labels.index(second)]
changes = category_changes(s1, s2)
if changes:
    st.dataframe(pd.DataFrame([(c, float(v)) for c, v in changes.items()], columns=["Category", f"Change (KES), {first} → {second}"]),
                 hide_index=True, use_container_width=True)
    up = [(c, v) for c, v in changes.items() if v > 0]
    if up:
        st.caption(f"Biggest increase: **{up[0][0]}** (+{fmt_kes(up[0][1])}).")
