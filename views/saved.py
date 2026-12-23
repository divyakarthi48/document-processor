import streamlit as st

import db
import report
import ui

ui.head("Saved documents", "Everything you saved, ready to download. Re-saving the same file replaces the old copy.")
saved = db.documents()
if db.HOSTED:
    st.info("Shared demo: your saved documents are private to this browser tab and are deleted when you close it. "
            "Download the CSV or JSON before you leave.")

with st.container(border=True, key="card-saved"):
    if saved.empty:
        ui.empty("Nothing saved yet", "Process a document, check it, and press Save document.")
    else:
        table = saved.drop(columns=["id", "statuses"]).copy()
        table.insert(2, "state", [report.STATE_PILL[report.review_state(r)][0] for _, r in saved.iterrows()])
        table["saved_at"] = table["saved_at"].str[:10]
        st.dataframe(table, hide_index=True, width="stretch", column_config={
            "file_name": "File", "doc_type": "Type", "state": "State", "saved_at": "Saved", "vendor": "Vendor",
            "number": "Number", "date": "Date", "total": st.column_config.NumberColumn("Total", format="₹%.2f"),
            "tax": st.column_config.NumberColumn("Tax", format="₹%.2f"), "items": "Line items", "name": "Name",
            "course": "Course or award", "issuer": "Issued by"})
        c1, c2, _ = st.columns([1, 1, 2])
        c1.download_button("Download CSV", db.to_csv(saved), "documents.csv", "text/csv", width="stretch")
        c2.download_button("Download JSON", db.to_json(), "documents.json", "application/json", width="stretch")
        with st.expander("Remove a saved document"):
            pick = st.selectbox("Document", saved["id"],
                                format_func=lambda i: saved.loc[saved.id == i, "file_name"].iloc[0])
            if st.button("Remove document"):
                db.delete(pick)
                st.rerun()