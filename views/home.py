from datetime import date

import streamlit as st

import db
import report
import ui

df = db.documents()
if db.HOSTED:
    note = "This is a demo: files are processed on a shared server and your saved results vanish when you close the tab."
else:
    note = "Everything stays on your computer."
ui.hero("Welcome back", "Read a document, check what the app found, fix anything doubtful, then save it. " + note,
        date.today().strftime("%d %b %Y"))
with st.container(key="cta"):
    st.page_link("views/process.py", label="Process documents", icon=":material/upload_file:")
st.write("")

if df.empty:
    with st.container(border=True, key="card-empty"):
        ui.empty("No documents saved yet", "Process your first invoice, receipt or certificate, then press Save document. "
                 "Your summary will appear here.")
    st.stop()

states = df.apply(report.review_state, axis=1)
spend, _ = report.spend_docs(df)
n_review = int((states == "review").sum())
n_fixed = int((states == "edited").sum())
ui.kpis([
    ("Documents saved", len(df), f"{df.doc_type.nunique()} type(s)", "files", "blue"),
    ("Need review", n_review, "flagged or missing values" if n_review else "nothing waiting", "alert", "amber" if n_review else "green"),
    ("Corrected by you", n_fixed, "values you edited or ticked", "pencil", "violet"),
    ("Total spend", f"₹{spend.total.sum():,.2f}", f"{len(spend)} invoice or receipt(s)", "wallet", "teal"),
])

left, right = st.columns([3, 2], gap="large")
with left, st.container(border=True, key="card-recent"):
    ui.card_title("Recent documents", "The last documents you saved.")
    rows = ""
    for _, r in df.head(6).iterrows():
        title = r.vendor if r.doc_type != "certificate" else (r["name"] or r.course)
        title = title if isinstance(title, str) and title.strip() else r.file_name
        when = r.date if isinstance(r.date, str) else r.saved_at[:10]
        has_total = r.doc_type != "certificate" and r.total == r.total and r.total is not None
        amount = f"₹{r.total:,.2f}" if has_total else (r.issuer if isinstance(r.issuer, str) else "")
        text, tone = report.STATE_PILL[report.review_state(r)]
        rows += (f'<div class="row">{ui.type_icon(r.doc_type)}<div class="main"><div class="t">{ui.esc(title)}</div>'
                 f'<div class="s">{ui.esc(r.doc_type.capitalize())} · {ui.esc(when)} · {ui.esc(r.file_name)}</div></div>'
                 f'<div class="amt{"" if has_total else " soft"}">{ui.esc(amount)}</div>{ui.pill(text, tone)}</div>')
    st.markdown(rows, unsafe_allow_html=True)

with right, st.container(border=True, key="card-types"):
    ui.card_title("Documents by type")
    counts = report.counts_by_type(df)
    colour = {"invoice": "#1F5BFF", "receipt": "#0A8F8F", "certificate": "#6A4BE0"}
    top = max(int(counts.Documents.max()), 1)
    bars = "".join(f'<div class="barlabel"><span>{t.capitalize()}</span><span>{c}</span></div>'
                   f'<div class="bar"><span style="width:{100 * c / top:.0f}%;background:{colour[t]}"></span></div>'
                   for t, c in zip(counts.Type, counts.Documents))
    st.markdown(bars, unsafe_allow_html=True)
    st.page_link("views/report.py", label="Open the full report", icon=":material/bar_chart:")