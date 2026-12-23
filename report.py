"""Summary numbers for the Report page: spend per vendor, counts per type, spend per month, how much was fixed by hand."""
import difflib
import json

import pandas as pd


def _key(name):
    return "".join(c for c in str(name).upper() if c.isalnum())


def group_vendors(names):
    """Map each vendor spelling to one shared name, so 'Appario Retail Pvt Ltd' and 'APPARIO RETAIL PVT. LTD'
    count as one vendor. Names that are 85%+ alike are merged; the first spelling seen is used."""
    canonical, mapping = [], {}
    for n in names:
        if not n or pd.isna(n):
            continue
        for c in canonical:
            if difflib.SequenceMatcher(None, _key(n), _key(c)).ratio() >= 0.85:
                mapping[n] = c
                break
        else:
            canonical.append(n)
            mapping[n] = n
    return mapping


def spend_docs(df):
    """Invoices and receipts that have both a vendor and a total (the only ones that can be counted as spend)."""
    money = df[df.doc_type.isin(["invoice", "receipt"])]
    ok = money[money.total.notna() & money.vendor.notna() & (money.vendor.astype(str).str.strip() != "")]
    return ok, len(money) - len(ok)


def spend_by_vendor(df):
    ok, _ = spend_docs(df)
    if ok.empty:
        return pd.DataFrame(columns=["Vendor", "Documents", "Total spend"])
    names = group_vendors(ok.vendor.tolist())
    g = ok.assign(Vendor=ok.vendor.map(names)).groupby("Vendor").agg(
        Documents=("total", "size"), **{"Total spend": ("total", "sum")}).reset_index()
    g["Total spend"] = g["Total spend"].round(2)
    return g.sort_values("Total spend", ascending=False).reset_index(drop=True)


def spend_by_month(df):
    ok, _ = spend_docs(df)
    ok = ok[ok.date.notna()]
    if ok.empty:
        return pd.DataFrame(columns=["Month", "Total spend"])
    g = ok.assign(Month=ok.date.str[:7]).groupby("Month")["total"].sum().round(2).reset_index()
    return g.rename(columns={"total": "Total spend"}).sort_values("Month")


def counts_by_type(df):
    c = df.doc_type.value_counts().reindex(["invoice", "receipt", "certificate"]).fillna(0).astype(int)
    return c.rename_axis("Type").reset_index(name="Documents")


def certificates_by_issuer(df):
    c = df[(df.doc_type == "certificate") & df.issuer.notna()]
    return c.issuer.value_counts().rename_axis("Issuer").reset_index(name="Certificates")


def review_stats(df):
    """How the values ended up: untouched, ticked as checked, or typed in by the user.
    Counts only fields that carry a value."""
    counts = {"edited": 0, "checked": 0, "confirmed": 0, "unverified": 0, "check": 0, "missing": 0}
    for _, row in df.iterrows():
        for field, status in json.loads(row.get("statuses") or "{}").items():
            if status in counts:
                counts[status] += 1
    return counts


CORE = {"invoice": ("vendor", "number", "date", "total"), "receipt": ("vendor", "number", "date", "total"),
        "certificate": ("name", "course", "issuer", "date")}


def review_state(row):
    """'review' = something is still flagged or missing, 'edited' = the user corrected values, 'ok' = nothing to do."""
    statuses = json.loads(row.get("statuses") or "{}")
    core = CORE.get(row.get("doc_type"), ())
    if any(s == "check" or (s == "missing" and k in core) for k, s in statuses.items()):
        return "review"
    if any(s in ("edited", "checked") for s in statuses.values()):
        return "edited"
    return "ok"


STATE_PILL = {"review": ("Needs review", "amber"), "edited": ("Corrected by you", "blue"), "ok": ("Confirmed", "green")}