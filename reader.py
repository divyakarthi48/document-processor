"""Turn an uploaded file (photo, text PDF or image-only PDF) into text.

No Streamlit in here, so the same code is used by the app and by evaluate.py.
"""
import os
import shutil
from dataclasses import dataclass, field

import cv2
import numpy as np
import pandas as pd
import pymupdf  # reads PDFs
import pytesseract
from PIL import Image, ImageOps
import io

from crop import crop_text_area
from extract import split_documents

# --- Find Tesseract on Windows even when it is not on PATH -------------------
if not shutil.which("tesseract"):
    for path in (
        os.environ.get("TESSERACT_CMD", ""),
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
    ):
        if path and os.path.exists(path):
            pytesseract.pytesseract.tesseract_cmd = path
            break

MIN_PDF_TEXT_CHARS = 50  # fewer characters than this = treat the PDF as a picture
MAX_OCR_PAGES = 5        # scanned PDFs: each page takes a few seconds, so read at most this many


@dataclass
class Doc:
    name: str
    text: str
    source: str            # "pdf-text" or "ocr"
    image: Image.Image     # original, for display
    method: str = ""       # which cleanup won (OCR only)
    confidence: float = 100.0
    words: pd.DataFrame | None = None   # OCR words with bounding boxes
    cleaned: np.ndarray | None = None
    row_text: str | None = None   # text PDFs only: words regrouped into rows by position (for item tables)
    n_docs: int = 1               # PDFs can hold several documents; only the first is read
    variants: list = field(default_factory=list)  # (method, text, words, confidence) for every cleanup tried
    pages: int = 1                # scanned PDFs: how many pages were read
    pages_total: int = 1          # ... and how many the file has


# --- Image cleanup + OCR ------------------------------------------------------
def _rotate(img, angle, fill):
    h, w = img.shape
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
    cos, sin = abs(m[0, 0]), abs(m[0, 1])
    nw, nh = int(h * sin + w * cos), int(h * cos + w * sin)
    m[0, 2] += nw / 2 - w / 2
    m[1, 2] += nh / 2 - h / 2
    return cv2.warpAffine(img, m, (nw, nh), flags=cv2.INTER_CUBIC, borderValue=fill)


def _find_tilt(gray):
    """Try -30..+30 degrees; text lines are straight when row sums vary most."""
    small = cv2.resize(gray, None, fx=0.5, fy=0.5) if gray.shape[1] > 1600 else gray
    ink = cv2.adaptiveThreshold(
        cv2.GaussianBlur(small, (5, 5), 0), 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 41, 15,
    )
    scores = {a: np.var(_rotate(ink, a, 0).sum(axis=1).astype(float)) for a in range(-30, 31, 2)}
    return max(scores, key=scores.get)


def prepare(image):
    """Candidate cleaned versions of the image (hard thresholding made OCR worse)."""
    gray = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2GRAY)
    if gray.shape[1] < 1500:
        s = 1500 / gray.shape[1]
        gray = cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
    tilt = _find_tilt(gray)
    straight = _rotate(gray, tilt, 255) if abs(tilt) >= 4 else gray
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    out = [("gray", gray), ("straightened", straight), ("straightened + contrast", clahe.apply(straight))]
    out += _photo_versions(image, clahe)
    return out


def _angle_score(img):
    """How much clear text OCR finds at this rotation: sum of confidence over confident words."""
    d = pytesseract.image_to_data(img, config="--psm 6", output_type=pytesseract.Output.DATAFRAME)
    d = d[(d.conf > 60) & d.text.notna()]
    return float(d.conf[d.text.astype(str).str.strip().str.len() >= 2].sum())


def _photo_versions(image, clahe):
    """Phone photo of a receipt: cut the background away, then try rotations and keep the one where the most
    text reads clearly. (The tilt finder is thrown off by curved paper and shadows.) Skipped for scans."""
    area = crop_text_area(image)
    if area is None:
        return []
    g = cv2.cvtColor(area, cv2.COLOR_RGB2GRAY)
    g = cv2.resize(g, None, fx=1500 / g.shape[1], fy=1500 / g.shape[1], interpolation=cv2.INTER_CUBIC)
    small = cv2.resize(g, None, fx=0.6, fy=0.6, interpolation=cv2.INTER_AREA)
    scores = {a: _angle_score(_rotate(small, a, 255)) for a in range(-30, 31, 6)}
    a0 = max(scores, key=scores.get)
    for a in (a0 - 3, a0 + 3):
        scores[a] = _angle_score(_rotate(small, a, 255))
    best = max(scores, key=scores.get)
    if scores[best] <= 0:
        return []
    rot = _rotate(g, best, 255) if best else g
    return [("cropped, rotated %d deg" % best, rot), ("cropped + contrast", clahe.apply(rot))]


def read_words(img):
    """Words with bounding boxes, so labels can later be matched to values by position."""
    d = pytesseract.image_to_data(img, config="--psm 6", output_type=pytesseract.Output.DATAFRAME)
    d = d[(d.conf >= 0) & d.text.notna()].copy()
    d["text"] = d.text.astype(str).str.strip()
    return d[d.text != ""]


def words_to_text(words):
    keys = ["page_num", "block_num", "par_num", "line_num"]
    return "\n".join(" ".join(g.text) for _, g in words.groupby(keys))


def ocr_image(image):
    """Run OCR on each candidate and keep the one with the highest average confidence."""
    results = []
    for name, img in prepare(image):
        words = read_words(img)
        if not words.empty:
            results.append((float(words.conf.mean()), name, img, words))
    if not results:
        return None, results
    # A cropped version can score a high average on a few lines while losing most of the page.
    # Only versions that keep most of the clearly read words may win.
    counts = [int((w.conf > 60).sum()) for _, _, _, w in results]
    keep = [r for r, c in zip(results, counts) if c >= 0.75 * max(counts)]
    return max(keep, key=lambda x: x[0]), results


def page_rows(page):
    """Group one PDF page's words into rows by vertical position, not by reading order.
    (Labels and values can come out in separate lists; their position tells which belong together.)"""
    words = sorted(page.get_text("words"), key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    rows, last = [], None
    for x0, y0, x1, y1, text, *_ in words:
        mid, tol = (y0 + y1) / 2, max((y1 - y0) * 0.5, 2)
        if last is None or abs(mid - last) > tol:
            rows.append([])
        rows[-1].append((x0, text))
        last = mid if last is None or abs(mid - last) > tol else (last + mid) / 2
    return "\n".join(" ".join(t for _, t in sorted(r)) for r in rows)


# --- Loading -------------------------------------------------------------------
def _ocr_pages(images):
    """OCR every page and join them into one document. Each page keeps its own best cleanup; the cross-check
    versions are the cleanups that exist on every page, joined page by page."""
    per = [ocr_image(im) for im in images]
    per = [(best, results) for best, results in per if best is not None]
    if not per:
        return None
    text = "\n".join(words_to_text(best[3]) for best, _ in per)
    words = pd.concat([best[3] for best, _ in per], ignore_index=True)
    score = sum(best[0] for best, _ in per) / len(per)
    names = set.intersection(*[{r[1] for r in results} for _, results in per])
    variants = []
    for name in [r[1] for r in per[0][1] if r[1] in names]:
        got = [next(r for r in results if r[1] == name) for _, results in per]
        variants.append((name, "\n".join(words_to_text(g[3]) for g in got),
                         pd.concat([g[3] for g in got], ignore_index=True), sum(g[0] for g in got) / len(got)))
    first = per[0][0]
    return text, words, score, first[1], first[2], variants, len(per)


def read_document(name: str, data: bytes, force_ocr: bool = False) -> Doc | None:
    pdf_text, row_text, n_docs = "", None, 1
    page_images, pages_total = [], 1
    if name.lower().endswith(".pdf"):
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            pages_total = len(pdf)
            # Text is cheap to read, so use up to 8 pages. "Invoice" is not always on page 1.
            pages = list(pdf)[:8]
            plain_pages = [p.get_text("text") for p in pages]
            row_pages = [page_rows(p) for p in pages]
            docs = split_documents(row_pages)          # keep only the first document in the file
            first = docs[0] if docs else []
            n_docs = len(docs)
            pdf_text = "\n".join(plain_pages[i] for i in first).strip()
            row_text = "\n".join(row_pages[i] for i in first)
            need_ocr = len(pdf_text) < MIN_PDF_TEXT_CHARS or force_ocr
            for p in list(pdf)[:(MAX_OCR_PAGES if need_ocr else 1)]:     # pictures only when OCR is needed
                pix = p.get_pixmap(dpi=200)
                page_images.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
            image = page_images[0]
    else:
        image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
        page_images = [image]

    if len(pdf_text) >= MIN_PDF_TEXT_CHARS and not force_ocr:
        return Doc(name, pdf_text, "pdf-text", image, row_text=row_text, n_docs=n_docs)

    got = _ocr_pages(page_images)
    if got is None:
        return Doc(name, "", "ocr", image, confidence=0.0)
    text, words, score, method, cleaned, variants, n_read = got
    return Doc(name, text, "ocr", image, method, score, words, cleaned, variants=variants,
               pages=n_read, pages_total=pages_total)