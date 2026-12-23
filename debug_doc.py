"""Show exactly what the app saw in one document, so a wrong result can be explained.

Usage:   py debug_doc.py samples/Invoice_02.pdf
         py debug_doc.py samples/Invoice_02.pdf --mask     (hides personal lines before you share the output)
"""
import re
import sys
from pathlib import Path

from classify import classify
from extract import extract_fields
from pipeline import process

PERSONAL = re.compile(r"ship(ping)?\s*to|bill(ing|ed)?\s*to|shipping address|billing address|deliver|customer|"
                      r"\bname\b|e-?mail|@|\bphone\b|\bmobile\b|\bmob\b|\bph\b", re.I)


def mask(text):
    out, hide = [], 0
    for line in text.splitlines():
        if PERSONAL.search(line):
            hide = 3                       # hide this line and the two after it (usually the name and address)
        if hide > 0:
            out.append("[hidden]")
            hide -= 1
            continue
        out.append(re.sub(r"\b\d{10}\b", "[phone]", line))
    return "\n".join(out)


def main(path, hide):
    p = Path(path)
    doc, res = process(p.name, p.read_bytes())
    show = mask if hide else (lambda t: t)
    print(f"FILE: {p.name}   read from: {doc.source}   type: {res.label}   scores: {res.scores}")
    for kind, why in res.reasons.items():
        if why:
            print(f"  {kind}: {', '.join(why)}")
    print("\\n--- FIELDS ---".replace("\\n", "\n"))
    fields = extract_fields(doc.text, res.label if res.label != "unsure" else res.guess,
                            doc.source, doc.words, doc.variants, doc.row_text)
    for k, v in fields.items():
        print(f"{k:7}| {str(v.value)[:40]:40}| {v.status:10}| evidence: {v.evidence!r} | {v.note[:110]}")
    print("\n--- TEXT (first 70 lines) ---")
    print("\n".join(show(doc.text).splitlines()[:70]))
    if doc.row_text:
        print("\n--- ROWS BY POSITION (first 70 lines) ---")
        print("\n".join(show(doc.row_text).splitlines()[:70]))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1], "--mask" in sys.argv)