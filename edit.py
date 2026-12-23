"""Turn what the user types in the editable table into checked values.
Rule: the user's edit always wins, but a date must be a real date and an amount must be a number."""
import datetime as dt
import re

import extract as ex

AMOUNTS = ("total", "tax")


def clean_value(name, text):
    """Return (value, error). An empty box means 'couldn't confirm' (None)."""
    text = ("" if text is None else str(text)).strip()
    if not text:
        return None, None
    if name == "date":
        found = [d for _, _, d, _ in ex._parse_dates(text) if d]
        if not found:
            return None, "Type the date as 2024-03-12 or 12/03/2024 (day first)."
        d = found[0]
        if d > dt.date.today() or d.year < 2000:
            return None, f"{d.isoformat()} is in the future or before 2000. Please check it."
        return d.isoformat(), None
    if name in AMOUNTS:
        num = re.sub(r"[₹,\s]|rs\.?|inr", "", text, flags=re.I)
        try:
            return f"{float(num):.2f}", None
        except ValueError:
            return None, "Type the amount as a number, for example 1234.50."
    return " ".join(text.split()), None


def build_records(fields, edited_rows):
    """fields: dict name -> Field (original reading). edited_rows: list of dicts with
    key, Value, Checked (what the user left in the table). Returns the final records."""
    out = []
    for row in edited_rows:
        f = fields[row["key"]]
        original = f.value or ""
        value, error = clean_value(row["key"], row["Value"])
        if error:
            out.append({"key": row["key"], "value": original or None, "status": f.status, "error": error})
            continue
        same = (value or "") == original or (row["key"] in AMOUNTS and value and original
                                             and abs(float(value) - float(original)) < 0.005)
        if not same:
            status = "edited"
        elif row.get("Checked") and f.status in ("check", "unverified", "missing"):
            status = "checked"
        else:
            status = f.status
        out.append({"key": row["key"], "value": value, "status": status, "error": None})
    return out


def items_summary(rows):
    """rows: edited line-item rows -> (count, sum). Blank amounts are ignored."""
    total, n = 0.0, 0
    for r in rows:
        try:
            amount = float(str(r.get("Amount")).replace(",", ""))
        except (TypeError, ValueError):
            continue
        total, n = total + amount, n + 1
    return n, round(total, 2)