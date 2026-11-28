from datetime import date

import pandas as pd
import streamlit as st

from core import services
from core.calculations import fmt_kg
from core.ui import run_action, season_picker, show_flash

st.title("🚚 Deliveries")
st.caption("Coffee delivered to the cooperative. Copy each receipt: date, kilograms and receipt number.")
season = season_picker()
show_flash()


def _default_date():
    today = date.today()
    return min(max(today, season.start_date), season.end_date)


# ---------------------------------------------------------------- add
with st.form("add_delivery", clear_on_submit=True):
    st.subheader(f"Add a delivery to {season.label}")
    c1, c2, c3 = st.columns(3)
    d = c1.date_input("Date", _default_date(), min_value=season.start_date,
                      max_value=season.end_date, format="DD/MM/YYYY")
    kg = c2.number_input("Kilograms", min_value=0.0, step=1.0, format="%.1f")
    receipt = c3.text_input("Receipt no.")
    notes = st.text_input("Notes (optional)")
    if st.form_submit_button("Save delivery", type="primary", use_container_width=True):
        run_action(services.add_delivery, season.id, d, kg, receipt, notes,
                   success=f"Saved {kg:,.1f} kg on {d:%d %b %Y}.")

# ---------------------------------------------------------------- list
rows = services.list_deliveries(season.id)
total = sum((r.kg for r in rows), start=0)

m1, m2 = st.columns(2)
m1.metric("Total delivered this season", fmt_kg(total))
m2.metric("Number of deliveries", len(rows))

if not rows:
    st.info("No deliveries recorded for this season yet.")
    st.stop()

df = pd.DataFrame([
    {"Date": r.delivery_date, "Kilograms": float(r.kg), "Receipt no.": r.receipt_no or "", "Notes": r.notes or ""}
    for r in rows
])
st.dataframe(df, hide_index=True, use_container_width=True,
             column_config={"Date": st.column_config.DateColumn(format="DD MMM YYYY"),
                            "Kilograms": st.column_config.NumberColumn(format="%.1f")})
st.download_button("Download as CSV", df.to_csv(index=False).encode(),
                   file_name=f"deliveries_{season.label.replace('/', '-')}.csv", mime="text/csv")

# ---------------------------------------------------------------- edit / delete
with st.expander("✏️ Fix or delete a delivery"):
    by_id = {r.id: r for r in rows}
    chosen = st.selectbox(
        "Choose the delivery", list(by_id),
        format_func=lambda i: f"{by_id[i].delivery_date:%d %b %Y} · {by_id[i].kg:,.1f} kg"
        + (f" · receipt {by_id[i].receipt_no}" if by_id[i].receipt_no else ""),
    )
    r = by_id[chosen]
    with st.form(f"edit_delivery_{r.id}"):
        c1, c2, c3 = st.columns(3)
        nd = c1.date_input("Date", r.delivery_date, min_value=season.start_date,
                           max_value=season.end_date, format="DD/MM/YYYY")
        nkg = c2.number_input("Kilograms", min_value=0.0, value=float(r.kg), step=1.0, format="%.1f")
        nrec = c3.text_input("Receipt no.", r.receipt_no or "")
        nnotes = st.text_input("Notes", r.notes or "")
        b1, b2 = st.columns(2)
        save = b1.form_submit_button("Save changes", type="primary", use_container_width=True)
        confirm = b2.checkbox("Yes, delete this delivery")
        delete = b2.form_submit_button("Delete", use_container_width=True)
    if save:
        run_action(services.update_delivery, r.id, season.id, nd, nkg, nrec, nnotes, success="Delivery updated.")
    if delete:
        if confirm:
            run_action(services.delete_delivery, r.id, success="Delivery deleted.")
        else:
            st.warning("Tick “Yes, delete this delivery” first.")
