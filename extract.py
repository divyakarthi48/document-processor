"""Day 5: pull out the date and the total, and check them.

Rule: never guess. Each field gets a status:
  confirmed   - passed a check (arithmetic, or exact PDF text with a clear label)
  unverified  - found by its label, but nothing to check it against
  check       - failed a check or looks doubtful: a person must look at it
  missing     - not found
"""
import datetime as dt
import difflib
import re
from dataclasses import dataclass

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
DATE_CONF = 85  # dates need more: one wrong digit (04 -> 14) still looks like a valid date
LOW_CONF = 70  # OCR confidence below this on the matched characters = doubtful


@dataclass
class Field:
    name: str
    value: str | None = None
    status: str = "missing"
    note: str = ""
    evidence: str = ""
    calculated: bool = False   # True when we worked the value out instead of reading it
    arith: bool | None = None  # True/False = the arithmetic check passed/failed, None = not checked
    data: object = None        # the detail rows behind the value (line items, tax lines)


def _line_conf(words, raw):
    """Lowest OCR confidence among the words that contain `raw` (None if not found / no OCR)."""
    if words is None:
        return None
    hit = words[words.text.str.contains(re.escape(raw), regex=True, na=False)]
    return float(hit.conf.min()) if len(hit) else None


# ---------------------------------------------------------------- dates -------
_FIX = str.maketrans({"O": "0", "o": "0", "l": "1", "I": "1", "S": "5"})  # only inside date-shaped text
_NUM = re.compile(r"(?<![\d/.\-])([0-9OolIS]{1,2})\s*([/\-.])\s*([0-9OolIS]{1,2})\s*\2\s*([0-9OolIS]{4}|[0-9OolIS]{2})(?!\d)")
_MON = "|".join(MONTHS)
_TXT1 = re.compile(rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?[\s\-/,.]*({_MON})[a-z]*\.?[\s\-/,.]*(\d{{4}}|\d{{2}})(?!\d)", re.I)
_TXT2 = re.compile(rf"\b({_MON})[a-z]*\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})(?!\d)", re.I)
_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")

_DATE_LABELS = [  # (tier, regex): lower tier = more trustworthy label
    (0, r"invoice\s*date|bill\s*date|bill\s*of\s*supply\s*date|date\s*of\s*invoice|inv\.?\s*date"),
    (9, r"due\s*date|date\s*of\s*birth|expiry|valid\s*(till|until)"),  # never the document date
    (2, r"order\s*date|ordered\s*on"),
    (1, r"\bdate\b|dated|issued\s*on|date\s*of\s*issue"),
]


def _year(y: int) -> int:
    if y >= 100:
        return y
    return 2000 + y if y <= dt.date.today().year % 100 + 1 else 1900 + y


def _parse_dates(line):
    """Yield (position, raw text, date or None, note) for every date-looking piece in a line."""
    for m in _NUM.finditer(line):
        d, mo, y = (int(x.translate(_FIX)) if x.translate(_FIX).isdigit() else -1
                    for x in (m.group(1), m.group(3), m.group(4)))
        note = ""
        try:
            value = dt.date(_year(y), mo, d)
        except ValueError:
            value, note = None, "not a real calendar date"
        if value and 1 <= d <= 12 and 1 <= mo <= 12 and d != mo and not note:
            note = "day-first assumed"
        yield m.start(), m.group(0), value, note
    for m in _TXT1.finditer(line):
        try:
            yield m.start(), m.group(0), dt.date(_year(int(m.group(3))), MONTHS[m.group(2).lower()], int(m.group(1))), ""
        except ValueError:
            yield m.start(), m.group(0), None, "not a real calendar date"
    for m in _TXT2.finditer(line):
        try:
            yield m.start(), m.group(0), dt.date(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2))), ""
        except ValueError:
            yield m.start(), m.group(0), None, "not a real calendar date"
    for m in _ISO.finditer(line):
        try:
            yield m.start(), m.group(0), dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))), ""
        except ValueError:
            yield m.start(), m.group(0), None, "not a real calendar date"


def _label_tier(prefix):
    """Tier of the label closest before a date (so 'INVOICE DATE x DUE DATE y' works)."""
    best = None
    for tier, pat in _DATE_LABELS:
        for m in re.finditer(pat, prefix, re.I):
            key = (m.end(), len(m.group(0)))   # nearest label wins; "due date" beats plain "date"
            if best is None or key >= best[0]:
                best = (key, tier)
    return None if best is None else best[1]


def extract_date(lines, source, words):
    found = []  # (tier or None, date, raw, note, line)
    for i, line in enumerate(lines):
        dates = list(_parse_dates(line))
        for pos, raw, value, note in dates:
            tier = _label_tier(line[:pos])
            if tier is None and not dates and False:
                pass
            found.append((tier, value, raw, note, line))
        # label on this line, date alone on the next line ("Date  Table  Cvr" / "04/07/17  20  2")
        if not dates and _label_tier(line) in (0, 1, 2) and i + 1 < len(lines):
            for pos, raw, value, note in list(_parse_dates(lines[i + 1]))[:1]:
                found.append((_label_tier(line), value, raw, note, lines[i + 1]))

    usable = [f for f in found if f[0] != 9]
    labelled = [f for f in usable if f[0] is not None]
    f = Field("date")
    if labelled:
        tier = min(x[0] for x in labelled)
        top = [x for x in labelled if x[0] == tier]
        distinct = {x[1] for x in top if x[1]}
        if any(x[1] is None for x in top) and not distinct:
            f.status, f.note, f.evidence = "check", f"'{top[0][2]}' is not a real date", top[0][2]
            return f
        if len(distinct) > 1:
            f.status = "check"
            f.note = "several different dates under the same label: " + ", ".join(sorted(str(d) for d in distinct))
            return f
        _, value, raw, note, line = top[0]
        f.value, f.evidence, f.note = value.isoformat(), raw, note
        f.status = "confirmed" if source == "pdf-text" else "unverified"
        if f.note == "day-first assumed" and source == "pdf-text":
            f.status = "confirmed"
    else:
        everything = {x[1] for x in usable if x[1]}
        if len(everything) == 1:
            _, value, raw, note, _ = usable[0]
            f.value, f.evidence, f.note = value.isoformat(), raw, ("no label, only date in the document. " + note).strip()
            f.status = "unverified"
        elif everything:
            f.status = "check"
            f.note = "several dates, none labelled: " + ", ".join(sorted(str(d) for d in everything))
            return f
        else:
            f.note = "no date found"
            return f

    today = dt.date.today()
    d = dt.date.fromisoformat(f.value)
    if d > today + dt.timedelta(days=1):
        f.status, f.note = "check", "date is in the future. " + f.note
    elif d.year < 2000:
        f.status, f.note = "check", "year before 2000. " + f.note
    conf = _line_conf(words, f.evidence)
    if conf is not None and conf < DATE_CONF and f.status != "check":
        f.status, f.note = "check", f"OCR unsure about these characters (confidence {conf:.0f}). " + f.note
    elif conf is not None:
        f.note = (f"OCR confidence {conf:.0f}. " + f.note)
    f.note = f.note.strip()
    return f


# --------------------------------------------------------------- amounts ------
_AMT = re.compile(r"(?<![\w.,])(\d{1,3}(?:,\d{2,3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)(?!\w)")
_ID_LINE = re.compile(r"gstin|gst\s*no|\bpan\b|fssai|tin\s*no|tax\s*no|\bkot\b|bill\s*no|invoice\s*no|"
                      r"order\s*id|\bph\s*[:.]|\b(phone|tel|mobile|mob)\s*(no\.?|number)?\s*[:.]|"
                      r"\bhsn\b|\bdate\b|\bcin\b", re.I)   # phone words only count as labels ("Phone:"), not in product names
_AM = r"a\w{2,5}t"  # amount, tolerant of OCR slips such as "Aount"
_TOTAL_TIERS = [
    (0, rf"grand\s*total|total\s*(invoice\s*)?{_AM}|total\s*invoice\s*value|{_AM}\s*(payable|due)|"
        rf"net\s*payable|total\s*payable|invoice\s*total|invoice\s*value|bill\s*{_AM}|balance\s*due"),
    (1, rf"(net|gross)\s*{_AM}"),
    (2, r"(?<![a-z])total\b"),
]
_NOT_TOTAL = re.compile(r"sub\s*-?\s*total|total\s*(qty|quantity|tax|items?|discount|saving|gst)|taxable|round", re.I)
_SUBTOTAL = re.compile(r"sub\s*-?\s*total|total\s*before\s*tax|taxable\s*(value|amount)", re.I)
_EXTRA = re.compile(r"cgst|sgst|igst|utgst|\bgst\b|gst\s*@|\bvat\b|\bcess\b|service\s*charge|packing|delivery|shipping|%", re.I)


def amounts(line):
    s = re.sub(r"\d{1,2}:\d{2}(:\d{2})?", " ", line)          # times such as 10:08
    s = re.sub(r"[\d.]+\s*%", " ", s)                          # percentages such as 18.90%
    s = re.sub(r"(rs\.?|inr|₹)\s*", " ", s, flags=re.I)        # currency signs
    return [(float(m.group(1).replace(",", "")), m.group(1)) for m in _AMT.finditer(s)]


def _amount_for_label(lines, i):
    """Last amount on the line; if there is none, the amount alone on the next short line."""
    a = amounts(lines[i])
    if a:
        return a[-1]
    if len(lines[i]) <= 40 and i + 1 < len(lines) and len(lines[i + 1]) <= 25:
        a = amounts(lines[i + 1])
        if a:
            return a[0]
    return None


_CHARGE = re.compile(r"service|packing|delivery|shipping|handling", re.I)
_HEADER_WORDS = re.compile(r"\bdescription\b|\bitem\s*name\b|\bitems?\b|\b[qo]ty\b|\bquantity\b|\brate\b|"
                           r"\bprice\b|\bamount\b|\bparticulars\b|\bproduct\b|\bunit\b", re.I)
_NOT_ITEM = re.compile(r"discount|saving|change|\btend\b|cash|debit|credit|round|items sold|thank|visit|return|"
                       r"survey|gift|job name|pro xtra|free item|balance|paid", re.I)
_NUMTOK = re.compile(r"^\(?\d[\d,]*(?:\.\d{1,2})?\)?$")   # must start with a digit
_CONT = re.compile(r"^\(?\s*(\d+)\s*@\s*(\d+(?:\.\d+)?)\s*\)?$")


def _is_end_of_items(line):
    if _ID_LINE.search(line):
        return False
    return bool(_SUBTOTAL.search(line) or any(re.search(p, line, re.I) for _, p in _TOTAL_TIERS)
                or re.match(r"^\W*(cgst|sgst|igst|utgst|gst|vat|tax)\b", line, re.I))   # a tax label STARTS the line


def _parse_item_line(line, need_decimals):
    tokens = line.replace("₹", " ").split()
    if len(tokens) > 1 and re.fullmatch(r"[A-Za-z]", tokens[-1]) and _NUMTOK.match(tokens[-2]):
        tokens.pop()                                    # trailing tax flag such as "T"
    nums = []
    while tokens and _NUMTOK.match(tokens[-1]):
        nums.insert(0, tokens.pop())
    if not nums or (need_decimals and "." not in nums[-1]):
        return None
    lead_qty = None
    if tokens and re.fullmatch(r"\d{6,}", tokens[0]):  # product code at the start
        tokens = tokens[1:]
    elif len(tokens) > 1 and re.fullmatch(r"\d{1,3}", tokens[0]):
        lead_qty, tokens = int(tokens[0]), tokens[1:]
    desc = " ".join(tokens).strip(" |}{-:.,")
    if sum(c.isalpha() for c in desc) < 3:
        return None
    vals = [float(n.strip("()").replace(",", "")) for n in nums]
    qty = rate = None
    strict = True
    if len(vals) == 3:                       # wide tables (HSN, tax columns...) have no simple qty x rate
        qty, rate = vals[-3], vals[-2]
    elif len(vals) == 2 and lead_qty is not None:
        qty, rate, strict = float(lead_qty), vals[0], False   # the leading number could be a serial number
    item = {"description": desc, "qty": qty, "rate": rate, "amount": vals[-1], "line_ok": None, "raw": line,
            "amount_raw": nums[-1]}
    if qty is not None and rate is not None:
        ok = abs(qty * rate - vals[-1]) <= 0.06
        item["line_ok"] = ok if (ok or strict) else None
    return item


def parse_items(lines):
    header = next((i for i, l in enumerate(lines)
                   if len({m.group(0).lower() for m in _HEADER_WORDS.finditer(l)}) >= 2), None)
    start = 0 if header is None else header + 1
    end = next((i for i in range(start, len(lines)) if _is_end_of_items(lines[i])), len(lines))
    items = []
    for line in lines[start:end]:
        c = _CONT.match(line)
        if c and items:                                   # "(5 @ 3.99)" belongs to the item above
            q, r = float(c.group(1)), float(c.group(2))
            items[-1].update(qty=q, rate=r, line_ok=abs(q * r - items[-1]["amount"]) <= 0.06)
            continue
        if _ID_LINE.search(line) or _NOT_ITEM.search(line):
            continue
        try:
            item = _parse_item_line(line, need_decimals=header is None)  # no header: only trust 12.34 style amounts
        except ValueError:      # a garbled OCR line must never stop the whole document
            item = None
        if item:
            items.append(item)
    return items


def _analyse(lines):
    """Find total candidates, the subtotal and the tax/charge lines."""
    cands = []
    for i, line in enumerate(lines):
        if _NOT_TOTAL.search(line) or _ID_LINE.search(line):
            continue
        for tier, pat in _TOTAL_TIERS:
            if re.search(pat, line, re.I):
                hit = _amount_for_label(lines, i)
                if hit:
                    cands.append((tier, hit[0], hit[1], i))
                break
    sub = None
    for i, line in enumerate(lines):
        if _SUBTOTAL.search(line):
            a = _amount_for_label(lines, i)
            if a:
                sub = (a[0], i)
                break
    best = None
    if cands:
        tier = min(c[0] for c in cands)
        best = max((c for c in cands if c[0] == tier), key=lambda c: c[1])  # final total is the biggest
    taxlines = []
    if sub:
        stop = best[3] if best and best[3] > sub[1] else len(lines)
        skip = {c[3] for c in cands}
        for i in range(sub[1] + 1, stop):
            line = lines[i]
            if i in skip or _ID_LINE.search(line) or not _EXTRA.search(line):
                continue
            a = amounts(line)
            if a:
                pct = re.search(r"(\d+(?:\.\d+)?)\s*%", line)
                label = re.split(r"[\d@:%]", line, 1)[0].strip(" .-") or "tax/charge"
                taxlines.append({"label": label, "pct": float(pct.group(1)) if pct else None,
                                 "amount": a[-1][0], "kind": "charge" if _CHARGE.search(line) else "tax",
                                 "raw": line})
    return cands, sub, best, taxlines


def extract_money(lines, source, words, item_lines=None):
    """Items, tax and total together, because they check each other."""
    cands, sub, best, taxlines = _analyse(lines)
    items = parse_items(item_lines or lines)
    items_sum = round(sum(i["amount"] for i in items), 2) if items else None
    extras = sum(t["amount"] for t in taxlines)

    # ---- total
    t = Field("total")
    base, base_name = None, ""
    if sub:
        base, base_name = sub[0], "subtotal"
    elif items_sum is not None:
        base, base_name = items_sum, "sum of items"
    if best:
        t.value, t.evidence = f"{best[1]:.2f}", best[2]
        if base is not None:
            expected = base + extras
            if abs(expected - best[1]) <= 1.0:
                t.status, t.arith = "confirmed", True
                t.note = f"{base_name} {base:.2f} + {len(taxlines)} tax/charge line(s) = {expected:.2f}"
            else:
                t.status, t.arith = "check", False
                t.note = (f"total printed as {best[1]:.2f}, but {base_name} + tax lines = {expected:.2f}. "
                          "One of them was misread, or there is a discount.")
        else:
            t.status = "confirmed" if source == "pdf-text" else "unverified"
            t.note = "exact PDF text, labelled total" if source == "pdf-text" else "nothing to check it against"
        conf = _line_conf(words, best[2])
        if conf is not None and conf < LOW_CONF and t.status != "check":
            t.status, t.note = "check", f"OCR unsure about these digits (confidence {conf:.0f}). " + t.note
    elif base is not None:
        calc = base + extras
        t.value, t.status, t.calculated = f"{calc:.2f}", "check", True
        t.note = (f"total line not read. CALCULATED from {base_name} {base:.2f} + {len(taxlines)} tax line(s); "
                  "may be incomplete or rounded. Compare with the document.")
    else:
        t.note = "no total found"

    # ---- tax
    x = Field("tax")
    tax_only = [l for l in taxlines if l["kind"] == "tax"]
    if tax_only:
        x.value, x.data = f"{sum(l['amount'] for l in tax_only):.2f}", taxlines
        x.arith = t.arith
        x.status = {True: "confirmed", False: "check", None: "unverified"}[t.arith]
        x.note = {True: "subtotal + tax lines match the total", False: "tax lines do not add up to the total",
                  None: "no total or subtotal to check against"}[t.arith]
        if sub:
            ok = [l for l in tax_only if l["pct"] and abs(sub[0] * l["pct"] / 100 - l["amount"]) <= 0.02]
            if ok:
                x.note += f". Rate check: {ok[0]['pct']:g}% of {sub[0]:.2f} = {ok[0]['amount']:.2f}"
    else:
        x.note = "no tax lines found (may be included in the prices)"

    # ---- items
    it = Field("items")
    if items:
        it.value, it.data = f"{len(items)} item(s), sum {items_sum:.2f}", items
        bad = [i["description"] for i in items if i["line_ok"] is False]
        if bad:
            it.status, it.note = "check", "qty x rate does not match the amount on: " + "; ".join(bad)
        elif sub:
            if abs(items_sum - sub[0]) <= 1.0:
                it.status, it.note = "confirmed", f"items add up to the subtotal ({sub[0]:.2f})"
            else:
                it.status = "check"
                it.note = f"items add up to {items_sum:.2f} but the subtotal is {sub[0]:.2f}: an item was missed or misread"
        elif best and abs(items_sum + extras - best[1]) <= 1.0:
            it.status, it.note = "confirmed", "items + tax lines = total"
        else:
            it.status, it.note = "unverified", "no subtotal to compare the items against"
        if source == "ocr" and it.status != "check":
            shaky = [i["description"] for i in items
                     if (_line_conf(words, i["amount_raw"]) or 100) < LOW_CONF]
            if shaky:
                it.status = "check"
                it.note = "OCR unsure about the amounts on: " + "; ".join(shaky[:3]) + ". " + it.note
    else:
        it.note = "no line items found"
    return {"items": it, "tax": x, "total": t}


# --------------------------------------------------- invoice / bill number ----
_VAL = r"([A-Za-z0-9][A-Za-z0-9\-/]{0,24})"
_SEP = r"[\s:#.\-;+|*~'\"=_,]*"
_NUMBER_LABELS = [  # (tier, regex with the value as group 1)
    (0, rf"(?:invoice|inv|bill\s*of\s*supply)\.?\s*(?:no\.?|number|num\.?|#){_SEP}{_VAL}"),  # a Bill of Supply is the invoice for GST-exempt sellers
    (1, rf"(?:bill|receipt|cash\s*memo|memo)\s*(?:no\.?|number|#|[:;+|]){_SEP}{_VAL}"),
    (2, rf"\b(?:tr|txn|transaction)\s*(?:#|no\.?|number){_SEP}{_VAL}"),  # not REF#: that is a bank/card reference
]
_LABEL_ONLY = re.compile(r"(?:invoice|inv|bill|receipt|memo|supply)\s*(?:no\.?|number|#)\s*[:#.\-]*\s*$", re.I)
_GSTIN = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z]\dZ[A-Z0-9]$", re.I)
_DATEISH = re.compile(r"^\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4}$")
_CONFUSED = str.maketrans({"O": "0", "o": "0", "I": "1", "l": "1"})


def _fix_number(tok):
    """Fix look-alike characters only where the context makes it safe: a short letter prefix
    followed by a run that is otherwise digits (ROO48O -> R00480). Words and mixed codes are left alone."""
    if re.search(r"[-/]", tok):
        return tok
    for n in range(0, 5):
        head, rest = tok[:n], tok[n:]
        real_digits = sum(c.isdigit() for c in rest)
        if (rest and len(rest) >= 3 and real_digits >= 2 and rest.translate(_CONFUSED).isdigit()
                and (n == 0 or head.isalpha())):
            return head + rest.translate(_CONFUSED)
    return tok


def _valid_number(tok):  # tok is already cleaned
    return (any(c.isdigit() for c in tok) and not _GSTIN.match(tok) and not _DATEISH.match(tok)
            and (len(tok) == 1 or len(set(tok)) > 1) and not re.fullmatch(r"\d{10}", tok))


def _number_candidates(lines):
    """Every (tier, token, line) that sits next to an invoice/bill number label."""
    cands = []
    for i, line in enumerate(lines):
        if re.search(r"gstin|\bpan\b|order\s*id", line, re.I) and not re.search(r"invoice|bill", line, re.I):
            continue
        for tier, pat in _NUMBER_LABELS:
            for m in re.finditer(pat, line, re.I):
                cands.append((tier, m.group(1), line))
        if _LABEL_ONLY.search(line) and i + 1 < len(lines):
            m = re.match(_VAL, lines[i + 1])
            if m:
                tier = 0 if re.search(r"inv", line, re.I) else 1
                cands.append((tier, m.group(1), lines[i + 1]))
    return cands


def extract_number(lines, source, words):
    fix = _fix_number if source == "ocr" else (lambda t: t)   # exact PDF text is never 'corrected'
    f = Field("number")
    cands = [(t, tok, ln) for t, tok, ln in _number_candidates(lines) if _valid_number(fix(tok))]
    if not cands:
        f.note = "no invoice/bill number found"
        return f
    tier = min(c[0] for c in cands)
    top = [c for c in cands if c[0] == tier]
    fixed = {fix(c[1]).upper() for c in top}
    if len(fixed) > 1:
        f.status, f.note = "check", "several different numbers under the same label: " + ", ".join(sorted(fixed))
        return f
    raw = top[0][1]
    f.value, f.evidence = fix(raw), raw
    f.status = "confirmed" if source == "pdf-text" else "unverified"
    notes = []
    if f.value != raw:
        notes.append(f"characters corrected ({raw} -> {f.value})")
    if source == "pdf-text":
        notes.append("exact PDF text, labelled")
    conf = _line_conf(words, raw)
    if conf is not None and conf < LOW_CONF:
        f.status = "check"
        notes.append(f"OCR unsure about these characters (confidence {conf:.0f})")
    f.note = ". ".join(notes)
    return f


# ----------------------------------------------------------------- vendor -------
_VENDOR_LABELS = [  # tried in this order: an explicit seller beats the issuer of the document.
    # Each must START the line, so "Amazon Seller Services Pvt. Ltd." is not mistaken for a "Seller:" label.
    re.compile(r"^\W*sold\s*by\b\s*[:\-]?\s*(.*)$", re.I),
    re.compile(r"^\W*(?:seller|supplier|vendor|merchant)(?:\s*name)?\s*(?:[:\-]\s*(.*)|)$", re.I),
    re.compile(r"^\W*(?:billed\s*(?:by|from)|bill\s*from)\b\s*[:\-]?\s*(.*)$", re.I),
]
_OTHER_PARTY = re.compile(r"^\W*(?:billed|bill|ship(?:ped|ping)?|sold|deliver(?:y|ed)?)\s*to\b|^\W*(?:customer|buyer|consignee)\b", re.I)
_TABLE_WORDS = re.compile(r"description|particulars|\bqty\b|quantity|\bhsn\b|\brate\b|\bamount\b|\bunit\b|"
                          r"\bitem|\btotal\b|invoice|order|\bdate\b|address|\bpan\b|gstin", re.I)
_NOT_NAME = re.compile(r"invoice|receipt|\btax\b|\bbill\b|memo|gstin|\bgst\b|\bpan\b|date|phone|\bph\b|mob|"
                       r"address|\broad\b|street|\bst\b|floor|lane|original|duplicate|page|customer|thank|welcome|"
                       r"feedback|survey|give us|www|\.com|@|visit|call", re.I)


def _name_like(line):
    letters = sum(c.isalpha() for c in line)
    body = len(line.replace(" ", ""))
    words = re.findall(r"[A-Za-z][A-Za-z&.'\-]+", line)
    tokens = line.split()
    real = [w for w in tokens if sum(c.isalpha() for c in w) >= 3]
    return (body and letters / body >= 0.85 and len(words) >= 2 and not any(c.isdigit() for c in line)
            and len(real) >= 0.6 * len(tokens)      # mostly real words, not OCR scraps like "se ee © CASH B I ta BS"
            and not _NOT_NAME.search(line) and len(line) <= 45)


def _tidy_name(name):
    """Drop OCR junk in front of a name: stray symbols and a lone lowercase letter ("a ARAHA ..." -> "ARAHA ...")."""
    name = re.sub(r"^[^A-Za-z0-9]+", "", name)
    name = re.sub(r"^[a-z]\s+(?=[A-Z])", "", name)
    return name.strip()


def extract_vendor(lines, source, words):
    f = Field("vendor")
    for pattern in _VENDOR_LABELS:
        for i, line in enumerate(lines):
            m = pattern.search(line)
            if not m:
                continue
            name = (m.group(1) or "").strip()
            if not name and i + 1 < len(lines):
                name = lines[i + 1].strip()
            name = re.split(r",|\bgstin\b|\bpan\b|\binvoice\b|\border\b|\bdate\b|\(", name, flags=re.I)[0].strip(" :-*")
            name = _tidy_name(name)
            if _OTHER_PARTY.match(name):   # side-by-side columns: "Billed From | Billed To" -> not a name
                continue
            if sum(c.isalpha() for c in name) >= 3 and not _TABLE_WORDS.search(name):
                f.value, f.evidence = name, name
                f.status = "confirmed" if source == "pdf-text" else "unverified"
                f.note = f"from the '{line.split(':')[0].strip()[:20]}' label" + (", exact PDF text" if source == "pdf-text" else "")
                return f
    if source == "pdf-text":   # PDF text has no reliable 'top of page', so do not guess
        f.note = "no 'Sold By' / 'Billed From' label found"
        return f
    for line in lines[:5]:
        if _name_like(line):
            f.value, f.evidence, f.status = _tidy_name(line.strip(" .,-")), line, "unverified"
            f.note = "taken from the first name-like line at the top (no label)"
            confs = [c for c in (_line_conf(words, t) for t in line.split() if len(t) > 2) if c is not None]
            if confs and min(confs) < LOW_CONF:
                f.status, f.note = "check", f"OCR unsure about some letters (lowest confidence {min(confs):.0f}). " + f.note
            return f
    f.note = "no readable business name at the top (it may be a logo, which OCR cannot read)"
    return f


# ------------------------------------------------- PDFs holding several documents ---
def split_documents(page_texts):
    """Flipkart/Amazon PDFs often hold several invoices (item, fees...). A page starts a new document when it
    carries an invoice/bill number that differs from the numbers seen so far; a page with no number continues
    the current document. Returns a list of page-index lists."""
    docs, cur, seen = [], [], set()
    for i, text in enumerate(page_texts):
        lines = [" ".join(l.split()) for l in text.splitlines() if l.strip()]
        nums = {t.upper() for tier, t, _ in _number_candidates(lines) if tier <= 1 and _valid_number(t)}
        if cur and seen and nums and nums.isdisjoint(seen):
            docs.append(cur)
            cur, seen = [i], set(nums)
        else:
            cur.append(i)
            seen |= nums
    if cur:
        docs.append(cur)
    return docs


# ------------------------------------------------------------------ entry -----
_RANK = {"confirmed": 3, "unverified": 2, "check": 1, "missing": 0}


def _clean_lines(text):
    return [" ".join(l.split()) for l in text.splitlines() if l.strip()]


def _read_lines(lines, doc_type, source, words):
    if doc_type == "certificate":
        import certificate
        return certificate.extract_certificate(lines, source, words)
    if doc_type not in ("invoice", "receipt"):
        return {"date": extract_date(lines, source, words)}
    money = extract_money(lines, source, words)
    return {"vendor": extract_vendor(lines, source, words),
            "number": extract_number(lines, source, words),
            "date": extract_date(lines, source, words),
            "items": money["items"], "tax": money["tax"], "total": money["total"]}


def _one_reading(text, doc_type, source, words, row_text=None):
    plain = _read_lines(_clean_lines(text), doc_type, source, words)
    if not row_text:
        return plain
    # Text PDFs: the position-based rows keep a label with its value ("Bill of Supply Number : NBABK...") even when
    # the plain text puts the value first. Trust the rows, and flag any field where the two readings disagree.
    rows = _read_lines(_clean_lines(row_text), doc_type, source, words)
    out = {}
    for name, r in rows.items():
        p = plain[name]
        if not r.value:
            out[name] = p
        elif p.value and name in ("vendor", "number", "date", "name", "course", "issuer") and not _same(name, r.value, p.value):
            r.status = "check"
            r.note = f"layout readings disagree: {r.value} (by position) vs {p.value} (plain text). " + r.note
            out[name] = r
        else:
            out[name] = r
    return out


def _same(name, a, b):
    if name in ("vendor", "name", "course", "issuer"):
        return difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() >= 0.85
    return a.upper() == b.upper()


def extract_fields(text, doc_type, source="ocr", words=None, variants=None, row_text=None):
    """Extract from the best reading, then compare with the other cleanup versions.
    If they disagree on a value, the field is flagged: use a field only when it is read consistently."""
    main = _one_reading(text, doc_type, source, words, row_text)
    if not variants or len(variants) < 2:
        return main
    readings = [(conf, _one_reading(t, doc_type, source, w)) for _, t, w, conf in variants]
    out = {}
    for name, field in main.items():
        cands = [(conf, r[name]) for conf, r in readings if r[name].value]
        if not cands:
            out[name] = field
            continue
        cands.sort(key=lambda c: (_RANK[c[1].status], not c[1].calculated, c[0]), reverse=True)
        best = cands[0][1]
        pool = [c[1] for c in cands if not c[1].calculated] or [c[1] for c in cands]
        others = sorted({c.value for c in pool if not _same(name, c.value, best.value)})
        if others:
            best.status = "check"
            best.note = ("different cleanups read different values: " + ", ".join([best.value] + others)
                         + ". " + best.note).strip()
        out[name] = best
    return out