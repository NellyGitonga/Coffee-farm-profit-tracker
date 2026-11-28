from datetime import date

import pandas as pd
import streamlit as st

from core import services
from core.calculations import fmt_kes
from core.ui import run_action, season_picker, show_flash

st.title("💸 Expenses")
st.caption("Money spent on the farm, copied from the expense book.")
season = season_picker()
show_flash()

seasons = services.list_seasons()
season_by_id = {s.id: s for s in seasons}
categories = services.list_categories()
cat_by_id = {c.id: c for c in categories}


def _default_date():
    return min(max(date.today(), season.start_date), season.end_date)


# ---------------------------------------------------------------- add
with st.form("add_expense", clear_on_submit=True):
    st.subheader("Add an expense")
    c1, c2, c3 = st.columns(3)
    d = c1.date_input("Date", _default_date(), format="DD/MM/YYYY")
    cat = c2.selectbox("Category", list(cat_by_id), format_func=lambda i: cat_by_id[i].name)
    amount = c3.number_input("Amount (KES)", min_value=0.0, step=100.0, format="%.2f")
    desc = st.text_input("Description (optional)", placeholder="e.g. 2 bags CAN fertiliser")
    season_choice = st.radio(
        "Season", ["auto", "selected"], horizontal=True,
        format_func=lambda x: "Pick from the date" if x == "auto" else f"Always {season.label}",
    )
    if st.form_submit_button("Save expense", type="primary", use_container_width=True):
        target = season if season_choice == "selected" else services.season_for_date(d)
        if target is None:
            st.error(f"No season covers {d:%d %b %Y}. Choose “Always {season.label}” or add a season.")
        else:
            run_action(services.add_expense, target.id, d, cat, amount, desc,
                       success=f"Saved {fmt_kes(amount)} to {target.label}.")

# ---------------------------------------------------------------- list + totals
rows = services.list_expenses(season.id)
total = sum((r.amount_kes for r in rows), start=0)
st.metric(f"Total spent in {season.label}", fmt_kes(total))

if not rows:
    st.info("No expenses recorded for this season yet.")
else:
    df = pd.DataFrame([
        {"Date": r.expense_date, "Category": r.category.name,
         "Description": r.description or "", "Amount (KES)": float(r.amount_kes)}
        for r in rows
    ])
    totals = df.groupby("Category", as_index=False)["Amount (KES)"].sum().sort_values("Amount (KES)", ascending=False)

    tab1, tab2 = st.tabs(["All expenses", "By category"])
    with tab1:
        pick = st.multiselect("Filter by category", sorted(df["Category"].unique()))
        shown = df[df["Category"].isin(pick)] if pick else df
        st.dataframe(shown, hide_index=True, use_container_width=True,
                     column_config={"Date": st.column_config.DateColumn(format="DD MMM YYYY"),
                                    "Amount (KES)": st.column_config.NumberColumn(format="localized")})
        if pick:
            st.caption(f"Filtered total: {fmt_kes(shown['Amount (KES)'].sum())}")
        st.download_button("Download as CSV", df.to_csv(index=False).encode(),
                           file_name=f"expenses_{season.label.replace('/', '-')}.csv", mime="text/csv")
    with tab2:
        st.bar_chart(totals, x="Category", y="Amount (KES)", horizontal=True)
        st.dataframe(totals, hide_index=True, use_container_width=True,
                     column_config={"Amount (KES)": st.column_config.NumberColumn(format="localized")})

    # ------------------------------------------------------------ edit / delete
    with st.expander("✏️ Fix, move or delete an expense"):
        by_id = {r.id: r for r in rows}
        chosen = st.selectbox(
            "Choose the expense", list(by_id),
            format_func=lambda i: f"{by_id[i].expense_date:%d %b %Y} · {by_id[i].category.name} · {fmt_kes(by_id[i].amount_kes)}",
        )
        r = by_id[chosen]
        with st.form(f"edit_expense_{r.id}"):
            c1, c2, c3 = st.columns(3)
            nd = c1.date_input("Date", r.expense_date, format="DD/MM/YYYY")
            ncat = c2.selectbox("Category", list(cat_by_id), index=list(cat_by_id).index(r.category_id),
                                format_func=lambda i: cat_by_id[i].name)
            namt = c3.number_input("Amount (KES)", min_value=0.0, value=float(r.amount_kes), step=100.0, format="%.2f")
            ndesc = st.text_input("Description", r.description or "")
            nseason = st.selectbox("Season", list(season_by_id), index=list(season_by_id).index(r.season_id),
                                   format_func=lambda i: season_by_id[i].label)
            b1, b2 = st.columns(2)
            save = b1.form_submit_button("Save changes", type="primary", use_container_width=True)
            confirm = b2.checkbox("Yes, delete this expense")
            delete = b2.form_submit_button("Delete", use_container_width=True)
        if save:
            run_action(services.update_expense, r.id, nseason, nd, ncat, namt, ndesc, success="Expense updated.")
        if delete:
            if confirm:
                run_action(services.delete_expense, r.id, success="Expense deleted.")
            else:
                st.warning("Tick “Yes, delete this expense” first.")

# ---------------------------------------------------------------- categories
with st.expander("🏷️ Manage categories"):
    with st.form("add_cat", clear_on_submit=True):
        c1, c2 = st.columns([3, 1])
        new = c1.text_input("New category", label_visibility="collapsed", placeholder="New category name")
        if c2.form_submit_button("Add", use_container_width=True):
            run_action(services.add_category, new, success=f"Category {new.strip()} added.")
    del_id = st.selectbox("Delete a category (only if no expense uses it)", [None, *cat_by_id],
                          format_func=lambda i: "—" if i is None else cat_by_id[i].name)
    if del_id and st.button("Delete category"):
        run_action(services.delete_category, del_id, success="Category deleted.")
