from datetime import date

import streamlit as st

from core import services
from core.calculations import fmt_kes, fmt_kg
from core.ui import run_action, season_picker, show_flash

st.title("💰 Payment")
st.caption("The cooperative pays once per season. Record that single payment here.")
season = season_picker()
show_flash()

payment = services.get_payment(season.id)
summary = services.season_summary(season.id)

if payment:
    st.success(f"Payment for {season.label} received on {payment.payment_date:%d %b %Y}.")
    c1, c2, c3 = st.columns(3)
    c1.metric("Amount received", fmt_kes(payment.amount_kes))
    c2.metric("Kilograms delivered", fmt_kg(summary.total_kg))
    c3.metric("Rate per kg", fmt_kes(summary.rate_per_kg, 2) if summary.rate_per_kg else "—")
    if payment.reference:
        st.caption(f"Reference: {payment.reference}")
    for note in summary.notes:
        st.warning(note)
else:
    st.info(f"No payment recorded for {season.label} yet. Status: **Awaiting payment**.")
    if summary.total_kg == 0:
        st.caption("Tip: record the season's deliveries first so the rate per kg can be worked out.")

with st.container(border=True):  # not a form, so the rate preview updates as you type
    st.subheader("Update the payment" if payment else "Record the payment")
    c1, c2 = st.columns(2)
    d = c1.date_input("Date received", payment.payment_date if payment else max(date.today(), season.start_date),
                      min_value=season.start_date, format="DD/MM/YYYY")
    amount = c2.number_input("Amount received (KES)", min_value=0.0, step=1000.0, format="%.2f",
                             value=float(payment.amount_kes) if payment else 0.0)
    ref = st.text_input("Reference (optional)", (payment.reference or "") if payment else "",
                        placeholder="e.g. bank slip or cheque number")
    notes = st.text_input("Notes (optional)", payment.notes if payment and payment.notes else "")
    if amount and summary.total_kg:
        st.caption(f"This works out at **{fmt_kes(amount / float(summary.total_kg), 2)} per kg** "
                   f"for {fmt_kg(summary.total_kg)}.")
    if st.button("Save payment", type="primary", use_container_width=True):
        run_action(services.save_payment, season.id, d, amount, ref, notes, success="Payment saved.")

if payment:
    with st.expander("Delete this payment"):
        st.write("Only do this if the payment was entered by mistake.")
        if st.checkbox("Yes, delete the payment for this season") and st.button("Delete payment"):
            run_action(services.delete_payment, season.id, success="Payment deleted.")
