"""Season Report: the full breakdown for one season, printable / downloadable."""

import html

import pandas as pd
import streamlit as st

from core import services
from core.calculations import fmt_kes, fmt_kg, fmt_pct
from core.ui import season_picker

season = season_picker()
s = services.season_summary(season.id)
deliveries = services.list_deliveries(season.id)
expenses = services.list_expenses(season.id)
payment = services.get_payment(season.id)

st.title(f"📄 Season report: {season.label}")
st.caption(f"{season.start_date:%d %b %Y} → {season.end_date:%d %b %Y} · Status: **{s.status}**")

lines = [
    ("Total coffee delivered", fmt_kg(s.total_kg)),
    ("Number of deliveries", str(s.delivery_count)),
    ("Payment received", fmt_kes(s.payment) if s.is_paid else "Awaiting payment"),
    ("Payment date", f"{payment.payment_date:%d %b %Y}" if payment else "—"),
    ("Rate per kg", fmt_kes(s.rate_per_kg, 2)),
    ("Total expenses", fmt_kes(s.total_expenses)),
    ("Cost per kg", fmt_kes(s.cost_per_kg, 2)),
    ("Break-even rate", fmt_kes(s.break_even_rate, 2)),
    ("Profit / loss", fmt_kes(s.profit)),
    ("Profit margin", fmt_pct(s.margin_pct).lstrip("+") if s.margin_pct is not None else "—"),
]
if not s.is_paid and s.estimate_payment is not None:
    lines.append((f"Estimated payment (at {s.estimate_source} rate)", fmt_kes(s.estimate_payment)))
    lines.append(("Estimated profit / loss", fmt_kes(s.estimate_profit)))

st.subheader("Summary")
st.table(pd.DataFrame(lines, columns=["", "Value"]).set_index(""))

st.subheader("Expenses by category")
cat_df = pd.DataFrame(
    [(c, float(v), float(v / s.total_expenses * 100)) for c, v in s.expenses_by_category.items()],
    columns=["Category", "KES", "% of total"],
)
if cat_df.empty:
    st.caption("No expenses.")
else:
    st.dataframe(cat_df, hide_index=True, use_container_width=True,
                 column_config={"KES": st.column_config.NumberColumn(format="localized"),
                                "% of total": st.column_config.NumberColumn(format="%.1f%%")})

with st.expander(f"All deliveries ({len(deliveries)})"):
    st.dataframe(pd.DataFrame([{"Date": d.delivery_date, "Kg": float(d.kg), "Receipt": d.receipt_no or ""}
                               for d in deliveries]), hide_index=True, use_container_width=True)
with st.expander(f"All expenses ({len(expenses)})"):
    st.dataframe(pd.DataFrame([{"Date": e.expense_date, "Category": e.category.name,
                                "Description": e.description or "", "KES": float(e.amount_kes)}
                               for e in expenses]), hide_index=True, use_container_width=True)


# ---------------------------------------------------------------- printable file
def _table(rows, header=None) -> str:
    head = "".join(f"<th>{html.escape(h)}</th>" for h in header) if header else ""
    body = "".join("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table>{'<tr>' + head + '</tr>' if head else ''}{body}</table>"


doc = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>Season report {html.escape(season.label)}</title>
<style>body{{font-family:Arial,sans-serif;max-width:800px;margin:2em auto;color:#222}}
table{{border-collapse:collapse;width:100%;margin-bottom:1.5em}}td,th{{border:1px solid #ccc;padding:6px 8px;text-align:left}}
th{{background:#f3ede4}}h1{{color:#5b3a1e}}</style></head><body>
<h1>Coffee farm season report: {html.escape(season.label)}</h1>
<p>{season.start_date:%d %b %Y} to {season.end_date:%d %b %Y} &middot; Status: <b>{html.escape(s.status)}</b></p>
<h2>Summary</h2>{_table(lines)}
<h2>Expenses by category</h2>{_table([(c, fmt_kes(v)) for c, v in s.expenses_by_category.items()], ["Category", "KES"])}
<h2>Deliveries</h2>{_table([(f"{d.delivery_date:%d %b %Y}", fmt_kg(d.kg), d.receipt_no or "") for d in reversed(deliveries)], ["Date", "Kilograms", "Receipt"])}
<h2>Expenses</h2>{_table([(f"{e.expense_date:%d %b %Y}", e.category.name, e.description or "", fmt_kes(e.amount_kes, 2)) for e in reversed(expenses)], ["Date", "Category", "Description", "KES"])}
</body></html>"""

st.download_button("⬇️ Download printable report", doc.encode("utf-8"),
                   file_name=f"season_report_{season.label.replace('/', '-')}.html", mime="text/html",
                   type="primary")
st.caption("Open the downloaded file and use your browser's **Print → Save as PDF** to get a PDF.")
