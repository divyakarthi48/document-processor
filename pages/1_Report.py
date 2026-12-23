import sys
from pathlib import Path

import streamlit as st

sys.path.append(str(Path(__file__).resolve().parent.parent))
import db
import report

st.set_page_config(page_title="Summary report", layout="centered")
st.title("Summary report")
st.caption("Built from the documents you saved on the main page.")

df = db.documents()
if df.empty:
    st.info("No saved documents yet. Process a document, check it, and press **Save to database**.")
    st.stop()

spend, skipped = report.spend_docs(df)
c1, c2, c3 = st.columns(3)
c1.metric("Documents saved", len(df))
c2.metric("Total spend", f"₹{spend.total.sum():,.2f}")
c3.metric("Vendors", report.spend_by_vendor(df).shape[0])
if skipped:
    st.caption(f"{skipped} invoice/receipt document(s) have no vendor or total, so they are not counted in spend.")

st.subheader("Documents by type")
types = report.counts_by_type(df)
st.bar_chart(types, x="Type", y="Documents", horizontal=True)

vendors = report.spend_by_vendor(df)
st.subheader("Spend per vendor")
if vendors.empty:
    st.caption("No invoice or receipt with a vendor and total is saved yet.")
else:
    st.bar_chart(vendors.head(10), x="Vendor", y="Total spend", horizontal=True)
    st.dataframe(vendors, hide_index=True, width="stretch")
    st.download_button("Download vendor summary (CSV)", vendors.to_csv(index=False).encode("utf-8-sig"),
                       "spend_per_vendor.csv", "text/csv")

months = report.spend_by_month(df)
if len(months) > 1:
    st.subheader("Spend per month")
    st.bar_chart(months, x="Month", y="Total spend")

issuers = report.certificates_by_issuer(df)
if not issuers.empty:
    st.subheader("Certificates by issuer")
    st.dataframe(issuers, hide_index=True, width="stretch")

st.subheader("How much was fixed by hand?")
r = report.review_stats(df)
total_fields = sum(r.values())
st.write(f"Of **{total_fields}** saved values: **{r['edited']}** were typed in by you, **{r['checked']}** were ticked "
         f"as checked, **{r['confirmed']}** were confirmed by the app's own checks, and **{r['unverified'] + r['check'] + r['missing']}** "
         "were left as the app read them (unverified, flagged or missing).")