import pandas as pd
import streamlit as st

import db
from edit import build_records, items_summary
from extract import extract_fields

from pipeline import process


@st.cache_resource(show_spinner=False)
def read_once(name, data):
    """Read each uploaded file only once (clicking a button reruns the page)."""
    return process(name, data)


st.set_page_config(page_title="Document Processor", layout="centered")
NAMES = {"vendor": "Vendor", "number": "Invoice / bill number", "date": "Date",
         "items": "Line items", "tax": "Tax", "total": "Total",
         "name": "Name", "course": "Course or award", "issuer": "Issued by"}
st.title("Document Processor")
st.caption("On a phone, tap the box below and choose Camera. Keep the page flat and well lit.")

files = st.file_uploader("Photos, scans or PDFs (you can pick several)", type=["jpg", "jpeg", "png", "pdf"],
                         accept_multiple_files=True)

batch = []   # documents ready to save with "Save all"
for n, file in enumerate(files or []):
    with st.container(border=True):
        st.markdown(f"### 📄 {file.name}")
        with st.spinner("Reading document..."):
            doc, result = read_once(file.name, file.getvalue())

        if doc is None or not doc.text.strip():
            st.warning("Couldn't read any text. Try a closer, sharper photo.")
        else:
            if result.label == "unsure":
                st.warning(
                    f"Couldn't confirm the document type (best guess: {result.guess}). "
                    "Please choose it below."
                )
                label = st.selectbox("Document type", ["invoice", "receipt", "certificate"],
                                     index=["invoice", "receipt", "certificate"].index(result.guess), key=f"type-{n}")
            else:
                label = result.label
                st.success(f"Document type: **{label}**")

            if getattr(doc, "pages_total", 1) > getattr(doc, "pages", 1):
                st.info(f"This scan has {doc.pages_total} pages. Only the first {doc.pages} were read.")
            elif getattr(doc, "pages", 1) > 1:
                st.caption(f"Read {doc.pages} pages and joined them into one document.")
            if getattr(doc, "n_docs", 1) > 1:
                st.info(f"This PDF holds {doc.n_docs} separate documents. Only the first one is read.")

            source = "text inside the PDF" if doc.source == "pdf-text" else f"OCR ({doc.method}, confidence {doc.confidence:.0f}/100)"
            st.caption(f"Read from: {source}")

            with st.expander("Why this type?"):
                for kind in result.scores:
                    st.write(f"**{kind}**: {result.scores[kind]} points")
                    for r in result.reasons[kind]:
                        st.write(f"- {r}")

            ICON = {"confirmed": "✅ confirmed", "unverified": "❔ unverified", "check": "⚠️ check", "missing": "❌ missing"}
            fields = extract_fields(doc.text, label, doc.source, doc.words, doc.variants, doc.row_text)
            st.subheader("Check and correct")
            st.caption("Fix any value in the **Value** column. Tick **Checked** once you have compared a value "
                       "with the document. Your changes are kept as you type.")
            shown = [f for f in fields.values() if f.name != "items"]
            table = pd.DataFrame([{"key": f.name, "Field": NAMES.get(f.name, f.name), "Value": f.value or "",
                                   "Status": ICON[f.status], "Checked": False, "Note": f.note} for f in shown])
            edited = st.data_editor(
                table, hide_index=True, width="stretch", key=f"fields-{n}-{file.name}-{label}",
                disabled=["Field", "Status", "Note"], column_order=["Field", "Value", "Status", "Checked", "Note"],
                column_config={"key": None, "Checked": st.column_config.CheckboxColumn("Checked", default=False)},
            )
            records = build_records(fields, edited.to_dict("records"))
            item_rows = []

            if "items" in fields and fields["items"].data:
                st.subheader("Line items")
                st.caption("You can change amounts, add a row (+) or delete one.")
                items_df = pd.DataFrame([{"Description": i["description"], "Qty": i["qty"], "Rate": i["rate"],
                                          "Amount": i["amount"]} for i in fields["items"].data])
                items_edit = st.data_editor(items_df, hide_index=True, width="stretch", num_rows="dynamic",
                                            key=f"items-{n}-{file.name}-{label}")
                item_rows = items_edit.to_dict("records")
                n_items, total_items = items_summary(item_rows)
                changed = not items_edit.reset_index(drop=True).equals(items_df)
                f_items = fields["items"]
                records.append({"key": "items", "value": f"{n_items} item(s), sum {total_items:.2f}",
                                "status": "edited" if changed else f_items.status, "error": None})
                shown_total = next((r["value"] for r in records if r["key"] == "total"), None)
                tax_value = next((r["value"] for r in records if r["key"] == "tax"), None)
                if shown_total:
                    expected = total_items + float(tax_value or 0)
                    if abs(expected - float(shown_total)) <= 1:
                        st.success(f"Items {total_items:.2f} + tax {float(tax_value or 0):.2f} = total {float(shown_total):.2f}. ✅")
                    else:
                        st.warning(f"Items {total_items:.2f} + tax {float(tax_value or 0):.2f} = {expected:.2f}, "
                                   f"but the total is {float(shown_total):.2f}. One of them is still wrong.")
            for r in records:
                if r["error"]:
                    st.error(f"{NAMES.get(r['key'], r['key'])}: {r['error']} (the old value is kept)")

            FINAL = {"confirmed": "✅ confirmed", "unverified": "❔ unverified", "check": "⚠️ check", "missing": "❌ missing",
                     "edited": "✏️ edited by you", "checked": "✅ checked by you"}
            order = [k for k in NAMES if any(r["key"] == k for r in records)]
            st.subheader("Final result")
            final = pd.DataFrame([{"Field": NAMES[r["key"]], "Value": r["value"] or "couldn't confirm",
                                   "Status": FINAL[r["status"]]} for k in order for r in records if r["key"] == k])
            st.dataframe(final, hide_index=True, width="stretch")
            st.session_state["final"] = {"file": file.name, "type": label, "records": records}
        if not any(r["error"] for r in records):
            batch.append((file, label, records, item_rows))

            if any(r["error"] for r in records):
                st.caption("Fix the red messages above before saving.")
            elif st.button("Save to database", type="primary", key=f"save-{n}"):
                doc_id, replaced = db.save(file.getvalue(), file.name, label, records, item_rows)
                st.success("Updated the saved copy of this document." if replaced else "Saved.")
            if "tax" in fields and fields["tax"].data:
                with st.expander("Tax and charges found"):
                    st.dataframe(
                        pd.DataFrame([{"Line": t["label"], "Rate %": t["pct"], "Amount": t["amount"], "Type": t["kind"]}
                                      for t in fields["tax"].data]),
                        hide_index=True, width="stretch",
                    )
            st.caption("unverified = read from the document but nothing to check it against. "
                       "check = failed a check, please look at the document.")

            st.subheader("Text found")
            st.text_area("Text", doc.text, height=260, label_visibility="collapsed", key=f"text-{n}")

            with st.expander("Original and cleaned image"):
                st.image(doc.image, caption="Original")
                if doc.cleaned is not None:
                    st.image(doc.cleaned, caption=f"Cleaned ({doc.method})")

if len(batch) > 1:
    if st.button(f"Save all {len(batch)} documents", type="primary", key="save-all"):
        for f_, label_, records_, items_ in batch:
            db.save(f_.getvalue(), f_.name, label_, records_, items_)
        st.success(f"Saved {len(batch)} documents.")

st.divider()
st.subheader("Saved documents")
saved = db.documents()
if saved.empty:
    st.caption("Nothing saved yet. Check a document above and press **Save to database**.")
else:
    st.dataframe(saved.drop(columns=["id", "statuses"]), hide_index=True, width="stretch")
    c1, c2 = st.columns(2)
    c1.download_button("Download all as CSV", db.to_csv(saved), "documents.csv", "text/csv", width="stretch")
    c2.download_button("Download all as JSON", db.to_json(), "documents.json", "application/json", width="stretch")
    with st.expander("Remove a saved document"):
        pick = st.selectbox("Document", saved["id"], format_func=lambda i: saved.loc[saved.id == i, "file_name"].iloc[0])
        if st.button("Remove"):
            db.delete(pick)
            st.rerun()