"""Look and feel shared by all pages: colours, cards, status badges, icons.
Anything that comes from a document is passed through html.escape before it goes into HTML."""
import html

import streamlit as st

# Simple line icons (24x24, stroke only)
_I = {
    "invoice": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
    "receipt": '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/><path d="M9 8h6M9 12h6"/>',
    "certificate": '<circle cx="12" cy="9" r="5"/><path d="M9 13.5L8 21l4-2.5 4 2.5-1-7.5"/>',
    "wallet": '<path d="M4 7a2 2 0 0 1 2-2h12v4"/><path d="M4 7v10a2 2 0 0 0 2 2h14V9H6a2 2 0 0 1-2-2z"/><circle cx="16" cy="14" r="1"/>',
    "alert": '<path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18h.01"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l3 3 5-6"/>',
    "pencil": '<path d="M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16z"/>',
    "files": '<path d="M8 3h8l4 4v11a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M4 8v11a2 2 0 0 0 2 2h9"/>',
    "upload": '<path d="M12 16V4M7 9l5-5 5 5M5 20h14"/>',
}
TYPE_TONE = {"invoice": "blue", "receipt": "teal", "certificate": "violet"}
STATUS = {  # key -> (label, tone)
    "confirmed": ("Confirmed", "green"), "unverified": ("Not checked", "grey"), "check": ("Please check", "amber"),
    "missing": ("Not found", "red"), "edited": ("Edited by you", "blue"), "checked": ("Checked by you", "green"),
}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
:root{
  --ink:#0F1B33; --muted:#66728A; --line:#E3E9F4; --bg:#F3F6FB; --card:#FFFFFF;
  --blue:#1F5BFF; --blue-d:#0B3FD1; --blue-l:#EAF0FF;
  --green:#0E8A4B; --green-l:#E5F6EC; --amber:#A8650A; --amber-l:#FFF3D9;
  --red:#C8321F; --red-l:#FDECE9; --grey:#556079; --grey-l:#EEF1F6;
  --teal:#0A8F8F; --teal-l:#E2F5F4; --violet:#6A4BE0; --violet-l:#EFEBFF;
}
.stApp, .stApp :where(p,h1,h2,h3,h4,h5,h6,label,button,input,textarea,li,td,th,a,div){
  font-family:'Plus Jakarta Sans','Inter','Segoe UI',system-ui,sans-serif;}
[data-testid="stAppViewContainer"], .stApp{background:var(--bg);}
#MainMenu, footer, [data-testid="stDecoration"]{display:none !important;}
[data-testid="stHeader"]{background:transparent;}
.block-container{padding-top:1.6rem; padding-bottom:4rem; max-width:1240px;}
h1,h2,h3{color:var(--ink); letter-spacing:-.01em;}

/* ---- sidebar ---- */
[data-testid="stSidebar"]{background:#fff; border-right:1px solid var(--line);}
[data-testid="stSidebar"] [data-testid="stSidebarNav"]{padding-top:.4rem;}
[data-testid="stSidebarNavLink"]{border-radius:12px; padding:.62rem .8rem; margin:2px 0; color:var(--muted); font-weight:600;}
[data-testid="stSidebarNavLink"]:hover{background:var(--grey-l); color:var(--ink);}
[data-testid="stSidebarNavLink"][aria-current="page"]{background:var(--blue); color:#fff;
  box-shadow:0 6px 16px rgba(31,91,255,.28);}
[data-testid="stSidebarNavLink"][aria-current="page"] *{color:#fff !important;}
[data-testid="stLogo"]{height:2.3rem;}

/* ---- hero banner ---- */
.hero{position:relative; overflow:hidden; border-radius:24px; padding:34px 38px 32px; color:#fff; margin-bottom:22px;
  background:linear-gradient(120deg,#1F5BFF 0%,#0B46E0 55%,#0A3BC2 100%); box-shadow:0 18px 40px rgba(31,91,255,.22);}
.hero:before,.hero:after{content:""; position:absolute; border-radius:28px; background:rgba(255,255,255,.08);}
.hero:before{width:260px;height:260px; right:-60px; top:-90px; transform:rotate(18deg);}
.hero:after{width:180px;height:180px; right:150px; bottom:-110px; transform:rotate(-12deg); background:rgba(255,255,255,.06);}
.hero h1{color:#fff; font-size:2rem; font-weight:800; margin:0 0 6px; padding:0; line-height:1.2;}
.hero p{color:rgba(255,255,255,.82); margin:0; font-size:1rem; max-width:560px;}
.hero .chip{display:inline-block; background:rgba(255,255,255,.16); border:1px solid rgba(255,255,255,.22);
  padding:5px 12px; border-radius:999px; font-size:.82rem; font-weight:600; margin-bottom:14px;}

/* ---- page heading ---- */
.pagehead{margin:2px 0 18px;} .pagehead h1{font-size:1.75rem; font-weight:800; margin:0; padding:0;}
.pagehead p{color:var(--muted); margin:4px 0 0; font-size:.98rem;}

/* ---- summary cards ---- */
.kpis{display:grid; grid-template-columns:repeat(auto-fit,minmax(196px,1fr)); gap:16px; margin:0 0 22px;}
.kpi{background:var(--card); border:1px solid var(--line); border-radius:20px; padding:16px 16px; display:flex; gap:12px;
  align-items:center; box-shadow:0 2px 10px rgba(16,32,72,.04);}
.kpi-ic{width:42px;height:42px;border-radius:13px; display:grid; place-items:center; flex:none;}
.kpi-ic svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round;}
.kpi-label{color:var(--muted); font-size:.85rem; font-weight:600; white-space:nowrap;}
.kpi-value{color:var(--ink); font-size:1.5rem; white-space:nowrap; font-weight:800; line-height:1.15;}
.kpi-note{color:var(--muted); font-size:.78rem;}

/* ---- cards (bordered containers with a key starting "card") ---- */
[class*="st-key-card"]{background:var(--card); border:1px solid var(--line) !important; border-radius:22px !important;
  box-shadow:0 2px 12px rgba(16,32,72,.05); padding:6px 10px;}
.card-title{font-size:1.08rem; font-weight:700; color:var(--ink); margin:2px 0 2px;}
.card-sub{color:var(--muted); font-size:.88rem; margin:0 0 10px;}

/* ---- badges ---- */
.pill{display:inline-flex; align-items:center; gap:6px; padding:3px 11px; border-radius:999px; font-size:.78rem; font-weight:700; white-space:nowrap;}
.pill:before{content:""; width:6px;height:6px;border-radius:50%; background:currentColor;}
.tone-blue{background:var(--blue-l); color:var(--blue-d);} .tone-green{background:var(--green-l); color:var(--green);}
.tone-amber{background:var(--amber-l); color:var(--amber);} .tone-red{background:var(--red-l); color:var(--red);}
.tone-grey{background:var(--grey-l); color:var(--grey);} .tone-teal{background:var(--teal-l); color:var(--teal);}
.tone-violet{background:var(--violet-l); color:var(--violet);}
.pill.plain:before{display:none;}

/* ---- file header inside a result card ---- */
.filehead{display:flex; align-items:center; gap:14px; flex-wrap:wrap; margin:6px 0 4px;}
.filehead .kpi-ic{width:42px;height:42px;border-radius:12px;}
.filehead .name{font-weight:700; font-size:1.05rem; color:var(--ink); word-break:break-all;}
.filehead .meta{color:var(--muted); font-size:.84rem;}
.filehead .badges{margin-left:auto; display:flex; gap:8px; flex-wrap:wrap;}

/* ---- tables written in HTML ---- */
.tbl{width:100%; border-collapse:collapse; font-size:.93rem;}
.tbl th{color:var(--muted); font-weight:600; text-align:left; padding:9px 12px; border-bottom:1px solid var(--line); font-size:.84rem;}
.tbl td{padding:12px; border-bottom:1px solid #EEF2F9; vertical-align:middle; color:var(--ink);}
.tbl tr:last-child td{border-bottom:0;} .tbl td.v{font-weight:600; word-break:break-word;} .tbl td.k{color:var(--muted);}
.tbl .none{color:var(--muted); font-style:italic; font-weight:500;}

/* ---- recent list ---- */
.row{display:flex; align-items:center; gap:14px; padding:12px 4px; border-bottom:1px solid #EEF2F9;}
.row:last-child{border-bottom:0;} .row .kpi-ic{width:40px;height:40px;border-radius:12px;}
.row .main{flex:1; min-width:0;} .row .t{font-weight:700; color:var(--ink); overflow:hidden; text-overflow:ellipsis; white-space:nowrap;}
.row .s{color:var(--muted); font-size:.83rem; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;}
.row .amt{font-weight:700; color:var(--ink); font-size:.92rem; max-width:170px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; text-align:right;}
.row .amt.soft{font-weight:500; color:var(--muted);}
.tbl td.n{color:var(--muted); font-size:.82rem; width:42%; line-height:1.35;}
.tbl td.v{min-width:120px;}
.bar{height:9px; border-radius:99px; background:var(--grey-l); overflow:hidden; margin:6px 0 14px;}
.bar span{display:block; height:100%; border-radius:99px;}
.barlabel{display:flex; justify-content:space-between; font-weight:600; font-size:.9rem;}
.empty{text-align:center; padding:34px 12px; color:var(--muted);} .empty b{color:var(--ink); display:block; font-size:1.05rem; margin-bottom:4px;}

/* ---- controls ---- */
.st-key-cta [data-testid="stPageLink"] a{background:var(--blue); color:#fff; border-color:var(--blue); box-shadow:0 6px 14px rgba(31,91,255,.25);}
.st-key-cta [data-testid="stPageLink"] a *{color:#fff;}
.st-key-cta [data-testid="stPageLink"] a:hover{background:var(--blue-d);}
.stButton>button, .stDownloadButton>button, [data-testid="stPageLink"] a{border-radius:12px; font-weight:700; padding:.55rem 1.1rem;
  border:1px solid var(--line); background:#fff; color:var(--ink);}
.stButton>button:hover,.stDownloadButton>button:hover{border-color:var(--blue); color:var(--blue);}
.stButton>button[kind="primary"]{background:var(--blue); color:#fff; border-color:var(--blue); box-shadow:0 6px 14px rgba(31,91,255,.25);}
.stButton>button[kind="primary"]:hover{background:var(--blue-d); color:#fff;}
[data-testid="stFileUploaderDropzone"]{border:2px dashed #B9CBFF; background:#F6F9FF; border-radius:20px; padding:30px;}
[data-testid="stFileUploaderDropzone"]:hover{border-color:var(--blue); background:var(--blue-l);}
[data-testid="stAlert"]{border-radius:14px;}
[data-testid="stExpander"]{border-radius:14px; border-color:var(--line);}
[data-testid="stDataFrame"], [data-testid="stDataEditor"]{border-radius:14px; overflow:hidden; border:1px solid var(--line);}

@media (max-width:700px){
  .block-container{padding-left:1rem; padding-right:1rem;}
  .hero{padding:24px 22px;} .hero h1{font-size:1.5rem;} .filehead .badges{margin-left:0;}
}
</style>
"""


def setup():
    st.markdown(CSS, unsafe_allow_html=True)


def esc(x):
    return html.escape("" if x is None else str(x))


def icon(name):
    return f'<svg viewBox="0 0 24 24">{_I[name]}</svg>'


def pill(text, tone="grey", plain=False):
    return f'<span class="pill tone-{tone}{" plain" if plain else ""}">{esc(text)}</span>'


def head(title, subtitle=""):
    st.markdown(f'<div class="pagehead"><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>', unsafe_allow_html=True)


def hero(title, text, chip=""):
    chip_html = f'<span class="chip">{esc(chip)}</span><br>' if chip else ""
    st.markdown(f'<div class="hero">{chip_html}<h1>{esc(title)}</h1><p>{esc(text)}</p></div>', unsafe_allow_html=True)


def kpis(cards):
    """cards: list of (label, value, note, icon_name, tone)"""
    out = "".join(
        f'<div class="kpi"><div class="kpi-ic tone-{tone}">{icon(ic)}</div><div><div class="kpi-label">{esc(label)}</div>'
        f'<div class="kpi-value">{esc(value)}</div><div class="kpi-note">{esc(note)}</div></div></div>'
        for label, value, note, ic, tone in cards)
    st.markdown(f'<div class="kpis">{out}</div>', unsafe_allow_html=True)


def card_title(title, sub=""):
    st.markdown(f'<div class="card-title">{esc(title)}</div>' + (f'<div class="card-sub">{esc(sub)}</div>' if sub else ""),
                unsafe_allow_html=True)


def empty(title, text):
    st.markdown(f'<div class="empty"><b>{esc(title)}</b>{esc(text)}</div>', unsafe_allow_html=True)


def type_icon(doc_type, cls="kpi-ic"):
    tone = TYPE_TONE.get(doc_type, "grey")
    return f'<div class="{cls} tone-{tone}">{icon(doc_type if doc_type in _I else "files")}</div>'