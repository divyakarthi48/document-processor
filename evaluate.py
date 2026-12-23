"""Measure classification accuracy on your labelled samples.

Usage:   py evaluate.py samples answer_key.csv
answer_key.csv columns: file,type,vendor,number,date,total   (only file and type are required;
optional extra columns: items = number of line items, tax = total tax amount;
certificates: name, course (course or award), issuer, date;
type = invoice / receipt / certificate, date = YYYY-MM-DD, total = plain number)
"""
import csv
import sys
from collections import Counter
from pathlib import Path

from extract import extract_fields
from pipeline import process


FIELDS = ("vendor", "number", "date", "items", "tax", "total", "name", "course", "issuer")


def _equal(name, read, truth):
    """Compare a read value with the answer-key value."""
    norm = lambda s: "".join(c for c in s.upper() if c.isalnum())
    if name == "date":
        return read == truth
    if name in ("total", "tax"):
        return abs(float(read) - float(truth)) < 0.005
    if name == "items":   # truth column = how many line items the document has
        return int(read.split()[0]) == int(float(truth))
    if name == "number":
        return norm(read) == norm(truth)
    import difflib   # vendor, name, course, issuer: tolerate small OCR slips
    return difflib.SequenceMatcher(None, norm(read), norm(truth)).ratio() >= 0.9


def main(folder, key_file):
    rows = list(csv.DictReader(open(key_file, newline="", encoding="utf-8-sig")))
    results, confusion = [], Counter()
    field_stats = {k: Counter() for k in FIELDS}
    for r in rows:
        path = Path(folder) / r["file"]
        if not path.exists():
            print(f"missing: {path}")
            continue
        doc, res = process(path.name, path.read_bytes())
        predicted = res.label if res else "unreadable"
        results.append((r["file"], r["type"], predicted, doc.source if doc else "-"))
        confusion[(r["type"], predicted)] += 1
        if doc and res:
            fields = extract_fields(doc.text, r["type"], doc.source, doc.words, doc.variants, doc.row_text)
            for name in FIELDS:
                truth = (r.get(name) or "").strip()
                if not truth or name not in fields:
                    continue
                f = fields[name]
                try:
                    right = f.value is not None and _equal(name, f.value, truth)
                except ValueError:
                    right = False
                flagged = f.status in ("check", "missing")
                kind = ("correct" if right and not flagged else
                        "correct but flagged" if right else
                        "wrong, flagged (caught)" if flagged else "WRONG, not flagged")
                field_stats[name][kind] += 1
                print(f"  {r['file']:26} {name:7} read={f.value} truth={truth} status={f.status} -> {kind}")

    wrong = [x for x in results if x[1] != x[2] and x[2] != "unsure"]
    asked = [x for x in results if x[2] == "unsure"]
    print(f"{'file':28} {'truth':12} {'predicted':12} source")
    for f, truth, pred, src in results:
        print(f"{f:28} {truth:12} {pred:12} {src}{'   <-- WRONG' if truth != pred and pred != 'unsure' else ('   (asked the user)' if pred == 'unsure' else '')}")
    n = len(results)
    right = n - len(wrong) - len(asked)
    print(f"\nClassification: {right} of {n} correct ({100 * right / max(n, 1):.0f}%), "
          f"{len(asked)} unsure (the app asked the user to choose), {len(wrong)} wrong")
    for name, stats in field_stats.items():
        n = sum(stats.values())
        if n:
            print(f"\n{name.capitalize()} accuracy ({n} documents with an answer):")
            for kind in ("correct", "correct but flagged", "wrong, flagged (caught)", "WRONG, not flagged"):
                print(f"  {kind:26} {stats[kind]}")
    print("\n--- Summary table (paste into your README) ---")
    print("| Field | Documents | Correct (not flagged) | Correct but flagged | Wrong but flagged | Wrong and NOT flagged |")
    print("|---|---|---|---|---|---|")
    print(f"| Document type | {len(results)} | {right} | - | {len(asked)} (app asked the user) | {len(wrong)} |")
    for name, stats in field_stats.items():
        n = sum(stats.values())
        if n:
            print(f"| {name.capitalize()} | {n} | {stats['correct']} | {stats['correct but flagged']} | "
                  f"{stats['wrong, flagged (caught)']} | {stats['WRONG, not flagged']} |")
    print("\nTruth -> predicted counts:")
    for (t, p), c in sorted(confusion.items()):
        print(f"  {t:12} -> {p:12} {c}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])