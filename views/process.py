import hashlib

import pandas as pd
import streamlit as st

import db
import report
import ui
from edit import build_records, items_summary
from extract import extract_fields
from pipeline import process

NAMES = {"vendor": "Vendor", "number": "Invoice / bill number", "date": "Date",
         "items": "Line items", "tax": "Tax", "total": "Total",
         "name": "Name", "course": "Course or award", "issuer": "Issued by"}
TYPES = ["invoice", "receipt", "certificate"]


def read_once(name, data):
    """Read each uploaded file only once per visitor (clicking a button reruns the page).
    The result lives in this visitor's session, never in memory shared with other visitors."""
    cache = st.session_state.setdefault("_read_cache", {})
    key = (name, hashlib.sha1(data).hexdigest())
    if key not in cache:
        if len(cache) >= 12:
            cache.pop(next(iter(cache)))
        cache[key] = process(name, data)
    return cache[key]


ui.head("Process documents", "Upload invoices, receipts or certificates. Check the values, fix what is wrong, then save.")
if db.HOSTED:
    st.warning("This is a shared demo. Your file is processed on the hosting server. Do not upload documents with "
               "private details. Saved results disappear when you close this tab, so download them first.")

with st.container(border=True, key="card-upload"):
    files = st.file_uploader("Drop files here or browse. On a phone, choose Camera and keep the page flat and well lit.",
                             type=["jpg", "jpeg", "png", "pdf"], accept_multiple_files=True)

batch = []   # documents ready to save with "Save all"
for n, file in enumerate(files or []):
    with st.container(border=True, key=f"card-file-{n}"):
        with st.spinner(f"Reading {file.name} ..."):
            doc, result = read_once(file.name, file.getvalue())

        if doc is None or not doc.text.strip():
            st.markdown(f'<div class="filehead">{ui.type_icon("files")}<div><div class="name">{ui.esc(file.name)}</div>'
                        f'<div class="meta">Nothing could be read</div></div></div>', unsafe_allow_html=True)
            st.warning("Couldn't read any text. Try a closer, sharper photo with the page flat and well lit.")
            continue

        if result.label == "unsure":
            label = st.selectbox(f"Couldn't confirm the type of {file.name} (best guess: {result.guess}). Choose it:",
                                 TYPES, index=TYPES.index(result.guess), key=f"type-{n}")
        else:
            label = result.label

        source = "Text inside the PDF" if doc.source == "pdf-text" else f"OCR, confidence {doc.confidence:.0f}/100"
        if getattr(doc, "pages", 1) > 1:
            source += f", {doc.pages} pages joined"

        fields = extract_fields(doc.text, label, doc.source, doc.words, doc.variants, doc.row_text)
        left, right = st.columns([3, 2], gap="large")

        with left:
            n_flag = sum(1 for f in fields.values() if f.status in ("check", "missing") and f.name not in ("items", "tax"))
            badges = ui.pill(label.capitalize(), ui.TYPE_TONE[label], plain=True)
            badges += ui.pill(f"{n_flag} to check", "amber") if n_flag else ui.pill("All values confirmed", "green")
            st.markdown(f'<div class="filehead">{ui.type_icon(label)}<div><div class="name">{ui.esc(file.name)}</div>'
                        f'<div class="meta">{ui.esc(source)}</div></div><div class="badges">{badges}</div></div>',
                        unsafe_allow_html=True)
            if getattr(doc, "pages_total", 1) > getattr(doc, "pages", 1):
                st.info(f"This scan has {doc.pages_total} pages. Only the first {doc.pages} were read.")
            if getattr(doc, "n_docs", 1) > 1:
                st.info(f"This PDF holds {doc.n_docs} separate documents. Only the first one is read.")

            ui.card_title("Check and correct", "Fix a value in the Value column. Tick Checked once you have compared it with the document.")
            shown = [f for f in fields.values() if f.name != "items"]
            table = pd.DataFrame([{"key": f.name, "Field": NAMES.get(f.name, f.name), "Value": f.value or "",
                                   "Status": ui.STATUS[f.status][0], "Checked": False} for f in shown])
            edited = st.data_editor(
                table, hide_index=True, width="stretch", key=f"fields-{n}-{file.name}-{label}",
                disabled=["Field", "Status"], column_order=["Field", "Value", "Status", "Checked"],
                column_config={"key": None, "Checked": st.column_config.CheckboxColumn("Checked", default=False)},
            )
            records = build_records(fields, edited.to_dict("records"))
            item_rows = []

            if "items" in fields and fields["items"].data:
                ui.card_title("Line items", "Change an amount, add a row with + or delete one.")
                items_df = pd.DataFrame([{"Description": i["description"], "Qty": i["qty"], "Rate": i["rate"],
                                          "Amount": i["amount"]} for i in fields["items"].data])
                items_edit = st.data_editor(items_df, hide_index=True, width="stretch", num_rows="dynamic",
                                            key=f"items-{n}-{file.name}-{label}")
                item_rows = items_edit.to_dict("records")
                n_items, total_items = items_summary(item_rows)
                changed = not items_edit.reset_index(drop=True).equals(items_df)
                records.append({"key": "items", "value": f"{n_items} item(s), sum {total_items:.2f}",
                                "status": "edited" if changed else fields["items"].status, "error": None})
                shown_total = next((r["value"] for r in records if r["key"] == "total"), None)
                tax_value = next((r["value"] for r in records if r["key"] == "tax"), None)
                if shown_total:
                    expected = total_items + float(tax_value or 0)
                    if abs(expected - float(shown_total)) <= 1:
                        st.success(f"Items {total_items:.2f} + tax {float(tax_value or 0):.2f} = total {float(shown_total):.2f}")
                    else:
                        st.warning(f"Items {total_items:.2f} + tax {float(tax_value or 0):.2f} = {expected:.2f}, "
                                   f"but the total is {float(shown_total):.2f}. One of them is still wrong.")
            for r in records:
                if r["error"]:
                    st.error(f"{NAMES.get(r['key'], r['key'])}: {r['error']} The old value is kept.")

            order = [k for k in NAMES if any(r["key"] == k for r in records)]
            rows = ""
            for k in order:
                r = next(x for x in records if x["key"] == k)
                text, tone = ui.STATUS[r["status"]]
                val = ui.esc(r["value"]) if r["value"] else '<span class="none">couldn\'t confirm</span>'
                note = fields[k].note if r["status"] in ("check", "missing", "unverified") and k in fields else ""
                rows += (f'<tr><td class="k">{NAMES[k]}</td><td class="v">{val}</td><td>{ui.pill(text, tone)}</td>'
                         f'<td class="n" title="{ui.esc(note)}">{ui.esc(note if len(note) <= 90 else note[:87].rstrip() + "...")}</td></tr>')
            ui.card_title("Final result", "This is what gets saved and exported.")
            st.markdown(f'<table class="tbl"><thead><tr><th>Field</th><th>Value</th><th>Status</th><th>Why</th></tr></thead>'
                        f'<tbody>{rows}</tbody></table>', unsafe_allow_html=True)

            st.write("")
            if any(r["error"] for r in records):
                st.caption("Fix the red messages above before saving.")
            else:
                batch.append((file, label, records, item_rows))
                if st.button("Save document", type="primary", key=f"save-{n}"):
                    _, replaced = db.save(file.getvalue(), file.name, label, records, item_rows)
                    st.success("Updated the saved copy of this document." if replaced else "Saved.")

        with right:
            ui.card_title("Original document", "Compare the values with the page.")
            st.image(doc.image, width="stretch")
            with st.expander("Why this type?"):
                for kind in result.scores:
                    st.write(f"**{kind.capitalize()}**: {result.scores[kind]} points")
                    for r in result.reasons[kind]:
                        st.write(f"- {r}")
            if "tax" in fields and fields["tax"].data:
                with st.expander("Tax and charges found"):
                    st.dataframe(pd.DataFrame([{"Line": t["label"], "Rate %": t["pct"], "Amount": t["amount"], "Type": t["kind"]}
                                               for t in fields["tax"].data]), hide_index=True, width="stretch")
            with st.expander("Text the app read"):
                st.text_area("Text", doc.text, height=240, label_visibility="collapsed", key=f"text-{n}")
            if doc.cleaned is not None:
                with st.expander(f"Cleaned image ({doc.method})"):
                    st.image(doc.cleaned, width="stretch")

if len(batch) > 1:
    if st.button(f"Save all {len(batch)} documents", type="primary", key="save-all"):
        for f_, label_, records_, items_ in batch:
            db.save(f_.getvalue(), f_.name, label_, records_, items_)
        st.success(f"Saved {len(batch)} documents. Open Saved documents or Report to see them.")