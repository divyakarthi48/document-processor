"""Local SQLite storage and CSV / JSON export. One row per saved document, plus its line items.
The database file (documents.db) holds personal data from your documents: do not upload it to GitHub."""
import hashlib
import json
import os
import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path

import pandas as pd

# On a public host (Streamlit Community Cloud runs apps from /mount/src) every visitor gets a private, temporary
# database that disappears with their browser tab. On your own computer there is one documents.db next to the app.
HOSTED = os.environ.get("DOC_HOSTED") == "1" or "/mount/src" in Path(__file__).resolve().as_posix()


def _path():
    if os.environ.get("DOC_DB"):
        return Path(os.environ["DOC_DB"])
    if HOSTED:
        import streamlit as st
        if "db_path" not in st.session_state:
            st.session_state["db_path"] = str(Path(tempfile.mkdtemp(prefix="docs_")) / "documents.db")
        return Path(st.session_state["db_path"])
    return Path(__file__).parent / "documents.db"
FIELDS = ["vendor", "number", "date", "total", "tax", "items", "name", "course", "issuer"]
COLUMNS = ["file_name", "doc_type", "saved_at"] + FIELDS


def _connect():
    con = sqlite3.connect(_path())
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("""CREATE TABLE IF NOT EXISTS documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT, file_hash TEXT UNIQUE, file_name TEXT, doc_type TEXT, saved_at TEXT,
        vendor TEXT, number TEXT, date TEXT, total REAL, tax REAL, items TEXT,
        name TEXT, course TEXT, issuer TEXT, statuses TEXT)""")
    con.execute("""CREATE TABLE IF NOT EXISTS line_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT, doc_id INTEGER REFERENCES documents(id) ON DELETE CASCADE,
        description TEXT, qty REAL, rate REAL, amount REAL)""")
    return con


def file_hash(data):
    return hashlib.sha256(data).hexdigest()


def _num(x):
    try:
        return float(str(x).replace(",", ""))
    except (TypeError, ValueError):
        return None


def save(data, file_name, doc_type, records, item_rows=None):
    """records: [{key, value, status}] (the Final result). Saving the same file again replaces the old row.
    Returns (id, replaced)."""
    vals = {r["key"]: r["value"] for r in records}
    statuses = {r["key"]: r["status"] for r in records}
    h = file_hash(data)
    with _connect() as con:
        old = con.execute("SELECT id FROM documents WHERE file_hash = ?", (h,)).fetchone()
        if old:
            con.execute("DELETE FROM documents WHERE id = ?", (old[0],))
        cur = con.execute(
            "INSERT INTO documents (file_hash, file_name, doc_type, saved_at, vendor, number, date, total, tax, items,"
            " name, course, issuer, statuses) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (h, file_name, doc_type, datetime.now().isoformat(timespec="seconds"), vals.get("vendor"),
             vals.get("number"), vals.get("date"), _num(vals.get("total")), _num(vals.get("tax")), vals.get("items"),
             vals.get("name"), vals.get("course"), vals.get("issuer"), json.dumps(statuses)))
        doc_id = cur.lastrowid
        for r in item_rows or []:
            if r.get("Description") or _num(r.get("Amount")) is not None:
                con.execute("INSERT INTO line_items (doc_id, description, qty, rate, amount) VALUES (?,?,?,?,?)",
                            (doc_id, r.get("Description"), _num(r.get("Qty")), _num(r.get("Rate")), _num(r.get("Amount"))))
    return doc_id, bool(old)


def documents():
    """All saved documents as a table (newest first)."""
    with _connect() as con:
        return pd.read_sql_query("SELECT id, " + ", ".join(COLUMNS) + ", statuses FROM documents ORDER BY id DESC", con)


def delete(doc_id):
    with _connect() as con:
        con.execute("DELETE FROM documents WHERE id = ?", (int(doc_id),))


def to_csv(df):
    return df.drop(columns=["id", "statuses"], errors="ignore").to_csv(index=False).encode("utf-8-sig")   # opens correctly in Excel


def to_json(doc_ids=None):
    """Nested JSON: each document with its fields, statuses and line items."""
    out = []
    with _connect() as con:
        q = "SELECT id, file_name, doc_type, saved_at, " + ", ".join(FIELDS) + ", statuses FROM documents"
        rows = con.execute(q + (" WHERE id IN (%s)" % ",".join("?" * len(doc_ids)) if doc_ids else "") + " ORDER BY id",
                           list(doc_ids or [])).fetchall()
        for row in rows:
            doc = dict(zip(["id", "file_name", "doc_type", "saved_at"] + FIELDS + ["statuses"], row))
            statuses = json.loads(doc.pop("statuses") or "{}")
            doc_id = doc.pop("id")
            keep = ["name", "course", "issuer", "date"] if doc["doc_type"] == "certificate" else \
                   ["vendor", "number", "date", "items", "tax", "total"]
            item = {"file": doc["file_name"], "type": doc["doc_type"], "saved_at": doc["saved_at"],
                    "fields": {k: {"value": doc[k], "status": statuses.get(k)} for k in keep}}
            if doc["doc_type"] != "certificate":
                item["line_items"] = [dict(zip(["description", "qty", "rate", "amount"], r)) for r in con.execute(
                    "SELECT description, qty, rate, amount FROM line_items WHERE doc_id = ? ORDER BY id", (doc_id,))]
            out.append(item)
    return json.dumps(out, indent=2, ensure_ascii=False).encode("utf-8")