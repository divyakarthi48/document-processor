"""Decide whether a document is an invoice, receipt or certificate.

Rule-based: each keyword adds points to a type. The result keeps the reasons, so you can
show *why* a document was classified. Anything unclear is labelled "unsure", never guessed.
Once you have 20+ labelled samples, a scikit-learn model can be compared against this.
"""
import difflib
import re
from dataclasses import dataclass, field

# (regex, points). Written for OCR text: lowercase, tolerant of spacing.
RULES = {
    "invoice": [
        (r"(?<!total )\binvoice\b(?! (value|amount|total))", 3),   # "Total Invoice Value" is a total, not a title
         (r"tax invoice", 2), (r"invoice\s*(no|number|date)\b|invoice\s*#\s*[:=\-]*\s*[a-z0-9]{3,}", 3),   # "INVOICE#" with nothing after it is just a printed blank
        (r"\bbill to\b", 2), (r"\bship to\b", 1), (r"due date", 2), (r"purchase order", 2),
        (r"(amount|balance) due", 2), (r"\bsold by\b", 1), (r"order id", 1), (r"\bhsn\b", 2),
        (r"unit price", 1), (r"bill of supply", 3),   # the invoice used by GST-exempt sellers
        # Indian tax-invoice wording. A shop receipt shows a GST number but rarely these.
        (r"\bpan\s*:?\s*[a-z]{5}\d{4}[a-z]", 2), (r"place of (supply|origin)", 2),
        (r"taxable (value|amount)", 2), (r"original for recipient", 2),
        (r"(billing|shipping) address", 2), (r"ship from", 1), (r"authori[sz]ed signatory", 1),
    ],
    "receipt": [
        (r"\breceipt\b", 3), (r"cash memo|cash\s*bill", 3), (r"thank(s| you)", 1), (r"visit(ing| again)", 2),
        (r"\bcash\b", 1), (r"bill\s*(no|#|:)", 2), (r"\bkot\b", 2), (r"\btable\b", 1),
        (r"(gross|net) amount", 1), (r"sub ?total", 1), (r"\bqty\b", 1), (r"cashier", 2),
        (r"\bupi\b|paid by|payment mode", 1), (r"service charge", 1), (r"bill\s*(date|time)", 2), (r"\bcovers?\b|\bshift\b", 1),
        # Wording on Indian shop bills (kirana, supermarket, petrol pump, medical store)
        (r"\bchange\b", 1), (r"total items|items sold|total qty", 1), (r"\bmrp\b", 1), (r"round(ed)?\s*of+\b", 1),
        (r"steward|captain|waiter|server\b|dine[ -]?in|take ?away|\btoken\b", 1),
        (r"paytm|phonepe|gpay|google pay|card payment", 1),
    ],
    "certificate": [
        (r"certificate", 3), (r"certif(y|ied)", 3), (r"successfully completed|has completed", 2),
        (r"awarded|presented to|in recognition", 2),
        (r"internship|participation|achievement|completion|workshop|training", 1),
        (r"program director|signature", 1),
    ],
}
# Words OCR often mangles (e.g. "Ceibficate"): accept close spellings too.
FUZZY = {"invoice": ("invoice", 3), "receipt": ("receipt", 3),
         "certificate": ("certificate", 3), "certify": ("certificate", 3)}

MIN_SCORE = 3   # below this we do not trust any type
MIN_MARGIN = 2  # winner must beat the runner-up by this much


@dataclass
class Result:
    label: str                       # invoice / receipt / certificate / unsure
    guess: str                       # best guess even when unsure
    scores: dict = field(default_factory=dict)
    reasons: dict = field(default_factory=dict)


def classify(text: str) -> Result:
    t = " ".join(text.lower().split())
    scores = {k: 0 for k in RULES}
    reasons = {k: [] for k in RULES}

    for kind, rules in RULES.items():
        for pattern, pts in rules:
            m = re.search(pattern, t)
            if m:
                scores[kind] += pts
                reasons[kind].append(f"{m.group(0).strip()} (+{pts})")

    tokens = set(re.findall(r"[a-z]{5,}", t))
    for word, (kind, pts) in FUZZY.items():
        if word in tokens:
            continue  # exact spelling already scored by the rules above
        close = difflib.get_close_matches(word, tokens, n=1, cutoff=0.8)
        if close:
            scores[kind] += pts
            reasons[kind].append(f"~{close[0]} looks like '{word}' (+{pts})")

    ranked = sorted(scores, key=scores.get, reverse=True)
    best, second = ranked[0], ranked[1]
    if scores[best] >= MIN_SCORE and scores[best] - scores[second] >= MIN_MARGIN:
        return Result(best, best, scores, reasons)
    return Result("unsure", best, scores, reasons)