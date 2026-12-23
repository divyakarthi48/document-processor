# AI-Powered Intelligent Document Processing System

A web app that reads **invoices, receipts and certificates** from a photo, scan or PDF. It cleans the image, reads the text with OCR, decides what kind of document it is, pulls out the key fields, **checks them**, and lets you correct anything doubtful before saving or exporting.

Built in 14 days with free tools only. No cloud services, no paid APIs, no LLM.

> **Design rule: never guess.** If a value fails a check or looks doubtful, the app flags it ("check") or says "couldn't confirm". It would rather ask you than show a wrong value as if it were reliable.

## What it does

1. **Upload** one or many files (jpg, png, pdf). On a phone you can take the photo straight from the upload box.
2. **Clean up the image** (grayscale, upscale, straighten, crop the paper out of the background) and **read the text** with OCR. PDFs with real text are read directly, with no OCR. Scanned PDFs are OCR'd page by page (up to 5 pages).
3. **Classify** the document: invoice, receipt or certificate. If it can't decide, it asks you.
4. **Extract fields**
   - Invoices and receipts: vendor, invoice/bill number, date, line items, tax, total
   - Certificates: name, course or award, issuer, date
5. **Validate**
   - Dates must be real calendar dates, not in the future, and day-first (Indian format)
   - Line items must add up to the subtotal, and subtotal + tax must equal the total
   - Values OCR is unsure about, or that different image cleanups read differently, are flagged
6. **Edit** the values in a table, tick "Checked", and fix line items.
7. **Save** to a local SQLite database and **export** to CSV or JSON.
8. **Report** page: spend per vendor, documents by type, spend per month, certificates by issuer, and how much was fixed by hand.

Each field gets a status:

| Status | Meaning |
|---|---|
| ✅ confirmed | passed a check, or exact PDF text with a clear label |
| ❔ unverified | read from the document, but nothing to check it against |
| ⚠️ check | failed a check or looks doubtful: look at the document |
| ❌ missing | not found: "couldn't confirm" |
| ✏️ edited by you / ✅ checked by you | set by the user in the table |

## Accuracy

Tested on **20 labelled Indian documents**: 6 invoices (PDF), 9 receipts (phone photos and scans) and 5 certificates.

**Document type:** 19 of 20 correct (95%), 0 wrong, 1 "unsure" (the app asked the user to choose).

**Invoice and receipt fields** (15 documents × 4 fields = 60 values):

| Field | Correct, not flagged | Correct but flagged | Wrong but flagged | Wrong and not flagged |
|---|---|---|---|---|
| Vendor | 10 | 2 | 3 | 0 |
| Invoice/bill number | 8 | 4 | 3 | 0 |
| Date | 9 | 3 | 3 | 0 |
| Total | 5 | 8 | 2 | 0 |
| **All** | **32** | **17** | **11** | **0** |

- **No silent errors:** every wrong value was flagged or marked "couldn't confirm".
- **Invoices (PDF):** 23 of 24 values correct and unflagged, the last one correct but flagged.
- **Receipts (phone photos):** 25 of 36 values correct. The weak spots are blurry, curved or faded thermal paper, and digit slips such as 04 read as 14. All wrong values were flagged.
- **Certificates:** layouts vary a lot. Many fields are flagged or "couldn't confirm" for the user to type in.

Reproduce the numbers with your own answer key:

```
py evaluate.py samples answer_key.csv
```

`answer_key.csv` columns: `file,type,vendor,number,date,total` and optionally `items,tax` and, for certificates, `name,course,issuer`. Put any value that contains a comma in double quotes.

## Setup (Windows)

1. Install **Python 3.10+** from python.org.
2. Install **Tesseract OCR** (the "UB Mannheim" Windows installer is the usual one). The app finds it automatically in the normal install folders, or set the environment variable `TESSERACT_CMD` to the path of `tesseract.exe`.
3. In the project folder:

```
py -m pip install -r requirements.txt
py -m streamlit run app.py
```

The app opens at http://localhost:8501. To use it from a phone on the same Wi-Fi, open `http://<your-computer's-IP>:8501`.

## How it works

```
upload ─► reader.py ─► classify.py ─► extract.py / certificate.py ─► edit.py ─► db.py ─► report.py
          (clean +      (rules +       (fields + checks)              (user      (SQLite,   (charts)
           OCR / PDF)    fuzzy match)                                  edits)     CSV/JSON)
```

| File | Job |
|---|---|
| `app.py` | Streamlit page: upload, results, editable tables, save, export |
| `pages/1_Report.py` | Summary report page |
| `reader.py`, `crop.py` | Image cleanup, background crop, rotation, OCR, PDF text and rows |
| `classify.py` | Rule-based document type with weighted keywords |
| `extract.py` | Dates, amounts, items, tax, totals, numbers, vendor + all the checks |
| `certificate.py` | Certificate name, course/award, issuer, date |
| `edit.py` | Turns user edits into validated values |
| `db.py` | SQLite storage, CSV and JSON export |
| `report.py` | Numbers for the Report page |
| `evaluate.py`, `debug_doc.py` | Accuracy measurement and per-file debugging |

Some of the lessons built in (from earlier OCR tests on printed labels):
- Validate every date, because OCR misreads digits.
- Fix characters only where context makes it safe.
- Match labels to values by position on the page, not by order.
- Read each image several ways (gray, straightened, contrast, cropped) and flag fields where the readings disagree.

## Tech stack

Python · Streamlit · Tesseract OCR (pytesseract) · OpenCV · Pillow · NumPy · pandas · PyMuPDF · SQLite

## Limitations

- Indian documents only: day-first dates, ₹, GSTIN/PAN/HSN.
- A text PDF containing several invoices reads **only the first one**.
- Scanned PDFs read up to **5 pages**, joined into one document. A scan holding several separate invoices is not split.
- Phone photos of crumpled or faded thermal receipts often need manual correction (the app flags them).
- Certificates have no fixed layout; wording the rules don't recognise gives "couldn't confirm".
- Handwriting is not supported.

## Privacy

Everything runs on your own computer. Uploaded documents are not sent anywhere. Saved results go to `documents.db` next to the app, and that file contains the contents of your documents. `.gitignore` keeps `documents.db`, `samples/` and CSV files out of Git: **do not publish them**.

## Possible next steps

- Read every document in a multi-document PDF (text PDFs with several invoices) and split scanned bundles
- Compare a trained classifier (scikit-learn) with the rules once there are more samples
- Try a second OCR engine (EasyOCR) for blurry phone photos
- Bulk export of the line items as their own table
