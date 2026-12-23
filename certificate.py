"""Certificate fields: name, course or award, issuer, date. Same rules as the rest of the app:
read only what the wording supports, check what can be checked, and say "couldn't confirm" instead of guessing."""
import datetime as dt
import re

import extract as ex

Field = ex.Field

_STOP = (r"offered by|issued by|organi[sz]ed by|conducted by|presented by|awarded by|powered by|in association|"
         r"under the|certificate id|credential|dated?\b|issued on|on this|held (on|at|from)|from\b.*\bto\b|"
         r"duration|grade|score|marks|signature|signed|director|principal|registrar|authori[sz]ed|place\s*[:\-]|\bat\b")
_INTRO = re.compile(r"(?:this\s+is\s+to\s+certify\s+(?:that)?|hereby\s+certif\w+\s+(?:that)?|"
                    r"(?:is\s+)?(?:proudly\s+|hereby\s+)?(?:presented|awarded|conferred|granted)\s+(?:to|upon)|"
                    r"certificate\s+is\s+(?:proudly\s+)?(?:presented|awarded)\s+to|"
                    r"presented\s+to|awarded\s+to|name\s*[:\-])\s*[:\-]?\s*(.*)$", re.I)
_COURSE = re.compile(r"(?:has\s+)?(?:successfully\s+|sucessfully\s+)?(?:completed|completing|completion\s+of|participated\s+in|attended|"
                     r"undergone|undergone|qualified\s+in|secured\s+\w+\s+(?:place|rank)\s+in|for\s+(?:successfully\s+completing|securing|winning|excellence|"
                     r"outstanding|active\s+participation|participating|his|her|their)|in\s+recognition\s+of|"
                     r"course\s*(?:name|title)?\s*[:\-]|program(?:me)?\s*[:\-]|workshop\s+on|training\s+(?:on|in)|"
                     r"internship\s+(?:in|on|as)|(?:the\s+)?(?:course|program(?:me)?|workshop|training|internship)\s+(?:on|in|titled|entitled|of|:))"
                     r"\s*[:\-]?\s*(.*)$", re.I)
_ISSUER_LABEL = re.compile(r"(?:issued|offered|organi[sz]ed|conducted|presented|awarded|authori[sz]ed|powered|provided)\s+by\s*[:\-]?\s*(.*)$", re.I)
_ORG = re.compile(r"\b(university|institute|institution|college|academy|school|foundation|association|society|council|board|"
                  r"ministry|department|technologies|technology|solutions|pvt|private|limited|ltd|llp|inc|corporation|"
                  r"club|trust|centre|center|labs?|systems|infotech|edu\w*|coursera|udemy|nptel|infosys|microsoft|google|"
                  r"amazon|ibm|cisco|oracle|linkedin|edx)\b", re.I)
_TITLE = re.compile(r"certificate\s+of\s+([A-Za-z ]{3,40})|certificate\s+in\s+([A-Za-z ]{3,40})", re.I)
_BAD_NAME = re.compile(r"certificate|certify|course|completion|achievement|award|presented|proudly|participation|"
                       r"appreciation|excellence|congratulations|university|institute|college|academy|signature|"
                       r"director|principal|date|this is|hereby|successfully|program|workshop|training", re.I)


def _cut(text):
    """Keep the part of a line before the next phrase (issuer, date, ...) starts."""
    text = re.split(rf"\s+(?:{_STOP})", " " + text, maxsplit=1, flags=re.I)[0]
    return text.strip(" :-,.*|_~'\"")


_TAIL = re.compile(r"(?:\s+(?:on|at|in|of|the|and|by|for|to|with|a|an|from|as))+$", re.I)
_SENTENCE = re.compile(r"\b(?:they|he|she|his|her|their|who|demonstrated|demonstrat\w+|skills?|performance|dedication|"
                       r"achieved|showed|shown|exhibited|appreciation|recognition|contribution|hard\s*work)\b", re.I)
_STARTS_BAD = re.compile(r"^\W*(?:they|he|she|his|her|their|who|has|have|had|is|are|was|and|with|that|which|"
                         r"the\s+(?:above|designated|said)|designated|above|said)\b", re.I)


def _tidy(text):
    return _TAIL.sub("", text).strip(" :-,.*|_~'\"")


def _conf(words, text):
    """Lowest OCR confidence over the longer words of `text` (None when not OCR)."""
    if words is None:
        return None
    confs = [c for c in (ex._line_conf(words, t) for t in re.findall(r"[A-Za-z0-9]{3,}", text)) if c is not None]
    return min(confs) if confs else None


def _finish(f, value, evidence, source, note, words, how_sure):
    f.value, f.evidence = value, evidence
    f.status = "confirmed" if (source == "pdf-text" and how_sure == "label") else "unverified"
    f.note = note + (", exact PDF text" if source == "pdf-text" else "")
    c = _conf(words, value)
    if c is not None and c < ex.LOW_CONF:
        f.status = "check"
        f.note = f"OCR unsure about some letters (lowest confidence {c:.0f}). " + f.note
    return f


def _name_ok(s):
    words = re.findall(r"[A-Za-z][A-Za-z.'\-]*", s)
    letters = sum(ch.isalpha() for ch in s)
    return (1 <= len(words) <= 6 and not any(ch.isdigit() for ch in s) and letters >= 3
            and letters / max(1, len(s.replace(" ", ""))) >= 0.85 and not _BAD_NAME.search(s)
            and len(s) <= 50 and not re.search(r"\b[a-z]{3,}(?:ed|ing)\b|\b(?:has|had|have|was|were|is)\b", s))


def extract_name(lines, source, words):
    f = Field("name")
    for i, line in enumerate(lines):
        m = _INTRO.search(line)
        if not m:
            continue
        same = re.split(r"\b(?:has|have|who|for|successfully|on|in)\b", m.group(1), maxsplit=1, flags=re.I)[0].strip(" :-,.")
        for cand in ([same] if same else []) + [lines[j].strip(" :-,.") for j in (i + 1, i + 2) if j < len(lines)]:
            cand = re.split(r"\b(?:has|have|who)\b", cand, maxsplit=1, flags=re.I)[0].strip(" :-,.")
            if _name_ok(cand):
                return _finish(f, cand.title() if cand.isupper() else cand, cand, source,
                               f"after '{line[:25].strip()}'", words, "label")
    f.note = "no 'certify that' / 'presented to' wording found"
    return f


def extract_course(lines, source, words):
    f = Field("course")
    for i, line in enumerate(lines):
        m = _COURSE.search(line)
        if not m:
            continue
        text = _cut(m.group(1))
        if _STARTS_BAD.match(text):          # "...completed the designated course and..." / ", they demonstrated..."
            continue
        nxt = i + 1
        while len(text) < 4 and nxt < len(lines):         # value on the next line
            text, nxt = _cut(lines[nxt]), nxt + 1
        # a title that wraps onto the next line
        if nxt < len(lines) and text and not re.search(rf"^(?:{_STOP})|^\W*(?:on|at)\b|\d{{4}}", lines[nxt], re.I) \
                and len(lines[nxt]) < 60 and ex._name_like(lines[nxt]) and len(text) < 40 \
                and (re.search(r"\b(?:in|the|of|on|for|and|to|at)$", text, re.I) or not _ORG.search(lines[nxt])):
            text = (text + " " + _cut(lines[nxt])).strip()
        text = re.sub(r"^(?:the\s+)?(?:course|program(?:me)?|workshop|training|internship)?\s*(?:on|in|titled|entitled|of)?\s*[:\-]?\s*",
                      "", text, flags=re.I).strip(" \"'“”")
        text = _tidy(text)
        if sum(ch.isalpha() for ch in text) >= 4 and not _BAD_NAME.fullmatch(text):
            _finish(f, text, text, source, f"after '{line[:25].strip()}'", words, "label")
            if _SENTENCE.search(text) or len(text.split()) > 8:
                f.status = "check"
                f.note = "this reads like a sentence, not a course or award name. " + f.note
            return f
    for line in lines[:8]:   # fall back to the title: "Certificate of Achievement"
        m = _TITLE.search(line)
        if m:
            what = (m.group(1) or m.group(2)).strip().title()
            f.value, f.evidence, f.status = f"Certificate of {what}", line, "check"
            f.note = "only the certificate title was found, not a course or event name"
            return f
    f.note = "no course / award wording found"
    return f


def extract_issuer(lines, source, words):
    f = Field("issuer")
    for i, line in enumerate(lines):
        m = _ISSUER_LABEL.search(line)
        if m:
            text = _tidy(_cut(m.group(1)))
            if len(text) < 3 and i + 1 < len(lines):
                text = _tidy(_cut(lines[i + 1]))
            if sum(ch.isalpha() for ch in text) >= 3:
                return _finish(f, text, text, source, f"after '{line[:25].strip()}'", words, "label")
    # no label: an organisation-looking line at the top or bottom of the page (never certain)
    n = len(lines)
    for line in lines[:4] + lines[max(4, n - 6):]:
        if _ORG.search(line) and len(line) <= 70 and not re.search(r"certif|presented|awarded|this is|\d{5,}", line, re.I):
            text = _tidy(_cut(line))
            if sum(ch.isalpha() for ch in text) >= 5:
                _finish(f, text, line, source, "taken from an organisation-looking line (no 'issued by' label)", words, "guess")
                f.status = "check"      # a guess from position only: never shown as read
                return f
    f.note = "no 'issued by' label or organisation name found"
    return f


def extract_cert_date(lines, source, words):
    f = ex.extract_date(lines, source, words)
    if f.value:
        return f
    # a range ("from 01/06/2024 to 30/06/2024"): show the end date but never as confirmed
    found = []
    for line in lines:
        for _, raw, d, _ in ex._parse_dates(line):
            if d:
                found.append((d, raw))
    ok = [(d, r) for d, r in found if dt.date(2000, 1, 1) <= d <= dt.date.today() + dt.timedelta(days=1)]
    if len(ok) == 2 and any(re.search(r"\bto\b|[-–]|till|until", " ".join(lines), re.I) for _ in [0]):
        d = max(ok)[0]
        f.value, f.evidence, f.status = d.isoformat(), " to ".join(r for _, r in sorted(ok)), "check"
        f.note = f"two dates found ({', '.join(sorted(r for _, r in ok))}): this looks like a range. Showing the end date, please check."
    return f


def extract_certificate(lines, source, words):
    return {"name": extract_name(lines, source, words), "course": extract_course(lines, source, words),
            "issuer": extract_issuer(lines, source, words), "date": extract_cert_date(lines, source, words)}