from classify import classify
from reader import read_document


def process(name: str, data: bytes):
    """Read a file and classify it. If PDF text gives no clear answer, try OCR too."""
    doc = read_document(name, data)
    if doc is None:
        return None, None
    result = classify(doc.text)
    if doc.source == "pdf-text" and result.label == "unsure":
        ocr_doc = read_document(name, data, force_ocr=True)
        ocr_result = classify(ocr_doc.text)
        if ocr_result.label != "unsure":
            return ocr_doc, ocr_result
    return doc, result
