import streamlit as st

import db
import report
import ui

ui.head("Summary report", "Spend, document counts and how much was corrected, based on your saved documents.")
df = db.documents()
if df.empty:
    with st.container(border=True, key="card-empty"):
        ui.empty("No saved documents yet", "Process a document, check it, and press Save document.")
    st.stop()

spend, skipped = report.spend_docs(df)
vendors = report.spend_by_vendor(df)
ui.kpis([
    ("Documents saved", len(df), "all types", "files", "blue"),
    ("Total spend", f"₹{spend.total.sum():,.2f}", f"{len(spend)} invoice or receipt(s)", "wallet", "teal"),
    ("Vendors", vendors.shape[0], "similar spellings merged", "receipt", "violet"),
])
if skipped:
    st.caption(f"{skipped} invoice or receipt(s) have no vendor or total, so they are not counted in spend.")

c1, c2 = st.columns(2, gap="large")
with c1, st.container(border=True, key="card-types"):
    ui.card_title("Documents by type")
    st.bar_chart(report.counts_by_type(df), x="Type", y="Documents", horizontal=True, color="#1F5BFF", height=230)
with c2, st.container(border=True, key="card-months"):
    ui.card_title("Spend per month")
    months = report.spend_by_month(df)
    if len(months) > 1:
        st.bar_chart(months, x="Month", y="Total spend", color="#0A8F8F", height=230)
    else:
        ui.empty("Not enough dates yet", "Save documents from at least two different months.")

with st.container(border=True, key="card-vendors"):
    ui.card_title("Spend per vendor", "Top 10 by total spend.")
    if vendors.empty:
        ui.empty("No spend to show", "An invoice or receipt needs both a vendor and a total.")
    else:
        st.bar_chart(vendors.head(10), x="Vendor", y="Total spend", horizontal=True, color="#1F5BFF", height=320)
        st.dataframe(vendors, hide_index=True, width="stretch", column_config={
            "Total spend": st.column_config.NumberColumn(format="₹%.2f")})
        st.download_button("Download vendor summary", vendors.to_csv(index=False).encode("utf-8-sig"),
                           "spend_per_vendor.csv", "text/csv")

c3, c4 = st.columns(2, gap="large")
with c3, st.container(border=True, key="card-issuers"):
    ui.card_title("Certificates by issuer")
    issuers = report.certificates_by_issuer(df)
    if issuers.empty:
        ui.empty("No certificates saved", "Issuers appear here once you save a certificate.")
    else:
        st.dataframe(issuers, hide_index=True, width="stretch")
with c4, st.container(border=True, key="card-fixed"):
    ui.card_title("How much was corrected by hand?")
    r = report.review_stats(df)
    total = max(sum(r.values()), 1)
    parts = [("Typed in by you", r["edited"], "#1F5BFF"), ("Ticked as checked", r["checked"], "#6A4BE0"),
             ("Confirmed by the app", r["confirmed"], "#0E8A4B"),
             ("Left as read, or flagged", r["unverified"] + r["check"] + r["missing"], "#A8650A")]
    st.markdown("".join(f'<div class="barlabel"><span>{n}</span><span>{v} of {total}</span></div>'
                        f'<div class="bar"><span style="width:{100 * v / total:.0f}%;background:{c}"></span></div>'
                        for n, v, c in parts), unsafe_allow_html=True)