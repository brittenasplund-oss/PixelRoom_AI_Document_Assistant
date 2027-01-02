"""PixelRoom AI Document Assistant. The version is APP_VERSION."""

import json
import logging
import re
from html import escape
from io import BytesIO
from pathlib import Path
from urllib.parse import quote
from zipfile import ZipFile

import streamlit as st

from assistant import components as ui
from assistant.ai import TARGET_LANGUAGES, AIError, Request, run_request
from assistant.documents import FILE_TYPES, MAX_FILE_MB, DocumentError, load_document
from assistant.safe_logging import log_error

# --------------------------------------------------------------------------
# Texts and icons
# --------------------------------------------------------------------------

APP_TITLE = "PixelRoomDesign – AI Document Assistant"
STATIC = Path(__file__).parent / "static"
LOGO_FILE = Path(__file__).parent / "Assets" / "logo.svg"
MAX_QUESTION = 1000
APP_VERSION = "v0.4 Beta Preview"  # Also in the headings of README.md and CHANGELOG.md.
FEEDBACK_EMAIL = "feedback@pixelroomdesign.com"
FEEDBACK_SUBJECT = "AI Document Assistant Beta Feedback"
FEEDBACK_TEXT = f"""Appversion: {APP_VERSION}
Språk: 

Problembeskrivning:


Steg för att återskapa problemet:
1. 
2. 
3. 

Förväntat resultat:


Faktiskt resultat:


Bifoga gärna en skärmdump om det hjälper.
"""
# Every sentence describes what the app does today. Update the text when the handling of documents changes.
PRIVACY_TITLE = "**🔒 Privacy & Security**"
PRIVACY_TEXT = """
- **Sparas inte permanent.** Appen behåller inget arkiv över dina dokument.
- **Behandlas tillfälligt.** Dokumentet hanteras tillfälligt på appens server medan du använder appen.
- **Skickas bara för AI-analys.** När du väljer en åtgärd skickas dokumentets text till Anthropic, som driver AI-tjänsten.
  Där raderas den normalt inom 30 dagar.
- **Tränar inte AI:n.** Enligt Anthropics villkor används text från appar som den här som standard inte till att träna
  deras modeller.
- **Rensas efteråt.** När du väljer ”Ny analys” tas dokumentet och resultatet bort från din session. När du lämnar appen
  avslutas sessionen. Den uppladdade filen rensas sedan automatiskt från serverns tillfälliga minne, vilket kan dröja en stund.
"""
log = logging.getLogger(__name__)

# The sage green of the buttons, from light to dark. The app icons in the static folder have it too.
BRAND_GREEN = ("#bdeaa9", "#96d587", "#7fc274")

STEPS = ["Välj dokument", "Uppladdat", "Välj åtgärd", "Resultat"]

ICONS = {
    "summary": '<rect x="4" y="3" width="16" height="18" rx="2.5"/><path d="M8 9h8M8 13.5h5"/>',
    "explain": '<path d="M9.5 17.5c0-2-3-3.2-3-7a5.5 5.5 0 0 1 11 0c0 3.8-3 5-3 7zM10 20.500h4'
               'M12 1v1.500M3.5 4.500l1.2 1M20.5 4.500l-1.2 1M1.5 11H3M21 11h1.5"/>',
    "translate": '<path d="M2.5 13 6.5 3l4 10M4 9.500h5M12.5 13h9M17 11v2M20 13c-1 4-4 6.5-7 8'
                 'M14.5 15.500c1.2 2.5 3.5 4.5 6.5 5.500M14 4c2.5 0 4 1 4 3.500M9 20c-2.5 0-4-1-4-3.5"/>',
    "ask": '<path d="M7 4h10a4 4 0 0 1 4 4v5a4 4 0 0 1-4 4h-5l-4.5 3.500V17H7a4 4 0 0 1-4-4V8a4 4 0 0 1 4-4z'
           'M8 10.600h.01M12 10.600h.01M16 10.600h.01"/>',
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "check": '<path d="M5 12.500l4.5 4.500L19 7"/>',
    "lines": '<path d="M3 6h18M3 12h2M9 12h12M3 18h13"/>',
}

# The keys are the action names that assistant.ai expects. Only the texts are for the screen.
ACTIONS = {
    "Summarize": {
        "icon": "summary", "title": "Sammanfatta", "text": "Få en snabb och tydlig sammanfattning.",
        "result": "Sammanfattning", "intro": "Här är en kort och tydlig sammanfattning av dokumentet.",
    },
    "Explain": {
        "icon": "explain", "title": "Förklara", "text": "Få en enkel och lättförståelig förklaring.",
        "result": "Förklaring", "intro": "Här är dokumentet förklarat på ett enkelt sätt.",
    },
    "Translate": {
        "icon": "translate", "title": "Översätt", "text": "Översätt dokumentet till ett annat språk.",
        "result": "Översättning", "card": "Översatt dokument", "intro": "Dokumentet är översatt till {detail}.",
    },
    "Ask Questions": {
        "icon": "ask", "title": "Fråga", "text": "Ställ egna frågor om dokumentet.",
        "result": "Svar", "intro": "{detail}",
    },
}

LANGUAGES = {
    "af": ("Afrikaans", "Afrikaans"), "sq": ("Albanian", "Albanska"), "am": ("Amharic", "Amhariska"),
    "ar": ("Arabic", "Arabiska"), "hy": ("Armenian", "Armeniska"), "az": ("Azerbaijani", "Azerbajdzjanska"),
    "bn": ("Bengali", "Bengali"), "bs": ("Bosnian", "Bosniska"), "bg": ("Bulgarian", "Bulgariska"),
    "ca": ("Catalan", "Katalanska"), "zh": ("Chinese", "Kinesiska"), "hr": ("Croatian", "Kroatiska"),
    "cs": ("Czech", "Tjeckiska"), "da": ("Danish", "Danska"), "prs": ("Dari", "Dari"), "nl": ("Dutch", "Nederländska"),
    "en": ("English", "Engelska"), "et": ("Estonian", "Estniska"), "fi": ("Finnish", "Finska"),
    "fr": ("French", "Franska"), "ka": ("Georgian", "Georgiska"), "de": ("German", "Tyska"), "el": ("Greek", "Grekiska"),
    "gu": ("Gujarati", "Gujarati"), "he": ("Hebrew", "Hebreiska"), "hi": ("Hindi", "Hindi"),
    "hu": ("Hungarian", "Ungerska"), "is": ("Icelandic", "Isländska"), "id": ("Indonesian", "Indonesiska"),
    "ga": ("Irish", "Iriska"), "it": ("Italian", "Italienska"), "ja": ("Japanese", "Japanska"),
    "kn": ("Kannada", "Kannada"), "ko": ("Korean", "Koreanska"), "ku": ("Kurdish", "Kurdiska"),
    "lv": ("Latvian", "Lettiska"), "lt": ("Lithuanian", "Litauiska"), "mk": ("Macedonian", "Makedonska"),
    "ms": ("Malay", "Malajiska"), "ml": ("Malayalam", "Malayalam"), "mr": ("Marathi", "Marathi"),
    "ne": ("Nepali", "Nepali"), "no": ("Norwegian", "Norska"), "ps": ("Pashto", "Pashto"), "fa": ("Persian", "Persiska"),
    "pl": ("Polish", "Polska"), "pt": ("Portuguese", "Portugisiska"), "pa": ("Punjabi", "Punjabi"),
    "ro": ("Romanian", "Rumänska"), "ru": ("Russian", "Ryska"), "sr": ("Serbian", "Serbiska"),
    "sk": ("Slovak", "Slovakiska"), "sl": ("Slovenian", "Slovenska"), "so": ("Somali", "Somaliska"),
    "es": ("Spanish", "Spanska"), "sw": ("Swahili", "Swahili"), "sv": ("Swedish", "Svenska"), "tl": ("Tagalog", "Tagalog"),
    "ta": ("Tamil", "Tamil"), "te": ("Telugu", "Telugu"), "th": ("Thai", "Thailändska"), "ti": ("Tigrinya", "Tigrinja"),
    "tr": ("Turkish", "Turkiska"), "uk": ("Ukrainian", "Ukrainska"), "ur": ("Urdu", "Urdu"),
    "vi": ("Vietnamese", "Vietnamesiska"),
}
LANGUAGE_DETAILS = {
    "simplified": "förenklad", "traditional": "traditionell", "brazil": "Brasilien", "brazilian": "Brasilien",
    "portugal": "Portugal", "british": "brittisk", "uk": "brittisk", "american": "amerikansk", "us": "amerikansk",
    "bokmål": "bokmål", "nynorsk": "nynorsk", "sorani": "sorani", "kurmanji": "kurmanji", "farsi": "farsi",
}

# Values that mean "we do not know". They are never shown.
MISSING = {"", "-", "not available", "n/a", "na", "unknown", "none", "null", "undefined", "unavailable", "error"}


def swedish_language(name: str) -> str:
    """Give the Swedish name of a language code or an English language name, or the name itself."""
    base, _, detail = name.strip().partition("(")
    words = re.split(r"[\s\-_]+", base.strip().lower())
    if words[0] in LANGUAGE_DETAILS and len(words) == 2:  # "Simplified Chinese"
        words.reverse()
    for code, (english, swedish) in LANGUAGES.items():
        if words[0] in (code, english.lower(), swedish.lower()):
            details = " ".join(words[1:] if len(words[0]) > 3 else []) or detail.rstrip(") ").lower()
            return f"{swedish} ({LANGUAGE_DETAILS[details]})" if details in LANGUAGE_DETAILS else swedish
    return name


def swedish_error(error: Exception, reasons: dict[str, str], otherwise: str) -> str:
    """Explain an error in Swedish. Only technical facts go to the log."""
    text = str(error)
    log_error(log, "The document was not accepted", error, logging.WARNING)
    if re.search("[åäöÅÄÖ]", text):
        return text
    return next((message for words, message in reasons.items() if re.search(words, text, re.IGNORECASE)), otherwise)


DOCUMENT_ERRORS = {
    r"password|encrypt|protected": "Dokumentet är lösenordsskyddat. Ta bort lösenordet och försök igen.",
    r"too (large|big)|size|\bMB\b": f"Filen är för stor. Den får vara högst {MAX_FILE_MB} MB.",
    r"scan|image|no (readable |selectable )?text|any text": "Dokumentet saknar läsbar text. Det kan vara en inskannad bild.",
    r"too long": "Dokumentet är för långt för att analyseras på en gång. Dela upp det och ladda upp en del i taget.",
    r"empty": "Filen är tom. Välj ett annat dokument.",
    r"type|format|support|extension": "Filtypen stöds inte. Välj ett annat dokument.",
}
DOCUMENT_ERROR = "Dokumentet kunde inte läsas. Kontrollera filen eller välj ett annat dokument."
AI_ERROR = "Något gick fel när dokumentet skulle analyseras. Försök igen."


# --------------------------------------------------------------------------
# Design
# --------------------------------------------------------------------------

def svg_url(svg: str) -> str:
    return f'url("data:image/svg+xml,{quote(svg)}")'


def leaf_branch(stem: str, leaves: list[tuple[int, int, int, float]]) -> str:
    """Draw a branch. Each leaf is (x, y, angle, scale) and grows to the right from its base."""
    drawn = "".join(
        f'<g transform="translate({x} {y}) rotate({angle}) scale({scale})">'
        '<path d="M0 0C22-34 74-40 122 0 78 32 26 28 0 0z" fill="url(#a)"/>'
        '<path d="M0 0C40-8 84-8 122 0 78 32 26 28 0 0z" fill="url(#b)"/>'
        '<path d="M0 0C40-8 84-8 122 0" fill="none" stroke="#b9d3b0" stroke-opacity=".55" stroke-width="1.3"/>'
        '<path d="M28-4 44-22M52-6 70-24M76-5 92-17M30-3 48 12M56-5 76 9" fill="none" stroke="#c9dfc0"'
        ' stroke-opacity=".16"/></g>'
        for x, y, angle, scale in leaves
    )
    return svg_url(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 300"><defs>'
        '<linearGradient id="a" x1="0" y1="1" x2="1" y2="0"><stop stop-color="#3f6348"/>'
        '<stop offset="1" stop-color="#8fb58a"/></linearGradient>'
        '<linearGradient id="b" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#7ba37a"/>'
        '<stop offset="1" stop-color="#345640"/></linearGradient></defs>'
        f'<path d="{stem}" fill="none" stroke="#55775a" stroke-width="3.5" stroke-linecap="round"/>{drawn}</svg>'
    )


LEAVES_TOP = leaf_branch(
    "M62-10C66 50 60 100 62 150",
    [(64, 20, -152, .8), (65, 36, 6, 1.45), (64, 62, 148, .95), (64, 72, 44, 1.2), (62, 142, 72, 1.1)],
)
LEAVES_BOTTOM = leaf_branch(
    "M300 310C268 250 246 214 248 160",
    [(248, 168, -62, 1.25), (252, 206, -155, 1.2), (270, 250, -58, .8), (268, 250, 178, 1.3), (292, 290, 156, 1.1)],
)
UPLOAD_ICON = svg_url(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 240"><defs>'
    '<linearGradient id="g" x2=".6" y2="1"><stop stop-color="#5d7a68"/><stop offset="1" stop-color="#5d7a68"'
    ' stop-opacity="0"/></linearGradient></defs>'
    '<path d="M70 42C20 38-4 76 6 120c12 58 34 112 90 112z" fill="url(#g)"/>'
    '<path d="M96 8h102l54 54v130a22 22 0 0 1-22 22H96a22 22 0 0 1-22-22V30A22 22 0 0 1 96 8z" fill="#5b7469"'
    ' stroke="#fbf8ef" stroke-width="12" stroke-linejoin="round"/><path d="M194 8v40a18 18 0 0 0 18 18h40z"'
    ' fill="#fbf8ef"/><path d="M116 90h90M116 121h90M116 152h42" stroke="#fbf8ef" stroke-width="11"'
    ' stroke-linecap="round"/><circle cx="244" cy="188" r="47" fill="#a5d8a1"/>'
    '<path d="M244 210v-42M225 186l19-19 19 19" fill="none" stroke="#0a2a1d" stroke-width="8"'
    ' stroke-linecap="round" stroke-linejoin="round"/></svg>'
)
CHECK_BADGE = svg_url(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="12" fill="#4f9540"/>'
    '<path d="M6.5 12.500l3.7 3.7 7.3-7.7" fill="none" stroke="#fff" stroke-width="2.2"'
    ' stroke-linecap="round" stroke-linejoin="round"/></svg>'
)

CSS = """
:root {
    --cream: #fbf8ef; --ink: #06281c; --mint: #a9e08f; --paper: #f5f4e8;
    --line: rgba(190, 222, 190, .32); --gap: 24px;
    --button: linear-gradient(180deg, BRAND_LIGHT 0%, BRAND_MIDDLE 52%, BRAND_DARK 100%);
    --glass: linear-gradient(155deg, rgba(104, 158, 118, .38) 0%, rgba(38, 82, 60, .34) 38%, rgba(9, 40, 30, .52) 100%);
    --shadow: 0 18px 40px rgba(0, 12, 8, .42), inset 0 1px 0 rgba(225, 245, 220, .16);
    --font: "SF Pro Display", -apple-system, BlinkMacSystemFont, "Segoe UI Variable Display", "Segoe UI",
        Inter, Roboto, "Helvetica Neue", Arial, sans-serif;
}

/* Page */
.stApp {
    color: var(--cream); font-family: var(--font); color-scheme: dark;
    background:
        radial-gradient(60% 50% at 78% 0%, rgba(70, 128, 90, .42), transparent 70%),
        radial-gradient(60% 45% at 40% 104%, rgba(38, 98, 66, .42), transparent 70%),
        linear-gradient(160deg, #0b3324 0%, #04211a 48%, #05271c 100%);
}
.stApp::before, .stApp::after {
    content: ""; position: absolute; width: clamp(130px, 21vw, 300px); aspect-ratio: 1;
    pointer-events: none; background: center / contain no-repeat; filter: drop-shadow(0 12px 14px rgba(0, 10, 6, .4));
}
.stApp::before { top: 0; left: 0; background-image: LEAVES_TOP; }
.stApp::after { right: 0; bottom: 0; background-image: LEAVES_BOTTOM; }
[data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stHeader"] { background: transparent; }
[data-testid="stAppViewContainer"] { z-index: 1; }
[data-testid="stMainBlockContainer"] { max-width: 860px; padding: 40px 24px 72px; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] { gap: var(--gap); }
.stApp :is(p, li, label, input, textarea, button, h1, h2, h3, h4, h5, h6),
[role="dialog"] :is(p, li, label, input, textarea, button, h1, h2, h3), [role="listbox"], [role="option"] { font-family: var(--font); }

/* Streamlit's own menu and status are in English and not a part of the app */
[data-testid="stToolbar"], [data-testid="stStatusWidget"], [data-testid="stDecoration"], [data-testid="stHeaderActionElements"] { display: none !important; }

/* Brand, steps and headings */
.pr-brand { text-align: center; line-height: 1.25; }
.pr-brand img { width: 84px; height: 84px; filter: drop-shadow(0 10px 18px rgba(0, 12, 6, .45)); }
.pr-brand div { margin-top: 8px; font-size: 23px; }
.pr-brand h1 { margin: 0; padding: 0; font: 650 30px/1.25 var(--font); color: var(--cream); letter-spacing: -.01em; }
.pr-brand.large img { width: 112px; height: 112px; }

.pr-steps { display: flex; margin: 4px auto 0 !important; padding: 0 !important; max-width: 700px; list-style: none; }
.pr-steps li { position: relative; flex: 1; margin: 0 !important; padding: 0 !important; text-align: center; font-size: 16px; }
.pr-steps li + li::before {
    content: ""; position: absolute; top: 16px; left: calc(-50% + 26px); right: calc(50% + 26px);
    height: 3px; border-radius: 3px; background: #6fae6c;
}
.pr-steps span {
    display: grid; place-items: center; width: 34px; height: 34px; margin: 0 auto 8px; border-radius: 50%;
    background: #97d78a; color: var(--ink); font-weight: 700; font-size: 18px;
}
.pr-steps img { width: 20px; height: 20px; }
.pr-steps li[aria-current] span { background: #b9ec9f; box-shadow: 0 0 16px rgba(170, 240, 140, .6); }

.pr-heading { margin: 12px 0 4px; text-align: center; }
.pr-heading h2 { margin: 0; padding: 0; font: 680 44px/1.15 var(--font); color: var(--cream); letter-spacing: -.015em; text-wrap: balance; }
.pr-heading img { display: block; width: 170px; height: 14px; margin: 14px auto 0; }
.pr-heading.hello h2 { font-size: 76px; line-height: 1; }
.pr-heading.hello img { width: 190px; margin-top: 10px; }
.pr-heading p { margin: 16px 0 0; font-size: 32px; line-height: 1.25; }

.pr-icon {
    display: grid; place-items: center; flex: none; width: 92px; height: 78px; border-radius: 20px; color: #0d3b28;
    background: linear-gradient(160deg, #e9f6cf, #bfe3a0); box-shadow: 0 8px 18px rgba(0, 14, 8, .3);
}
.pr-icon img { width: 50px; height: 50px; }
.pr-result-head { display: flex; align-items: center; gap: 24px; margin: 8px 0 0; }
.pr-result-head .pr-icon { width: 84px; height: 84px; }
.pr-result-head h2 { margin: 0; padding: 0; font: 680 40px/1.15 var(--font); color: var(--cream); letter-spacing: -.015em; }
.pr-result-head p { margin: 6px 0 0; font-size: 19px; line-height: 1.4; overflow-wrap: anywhere; }

/* Document card */
.pr-document {
    position: relative; display: flex; align-items: center; gap: 32px; padding: 30px 40px; border-radius: 32px;
    border: 1px solid var(--line); background: var(--glass); box-shadow: var(--shadow);
}
.pr-document > img { flex: none; width: 82px; height: 98px; filter: drop-shadow(0 8px 12px rgba(0, 12, 8, .35)); }
.pr-document > div { flex: 1; min-width: 0; padding-left: 32px; border-left: 1px solid rgba(190, 222, 190, .3); }
.pr-document strong { display: block; font-size: 29px; font-weight: 650; line-height: 1.25; overflow-wrap: anywhere; }
.pr-document ul { display: flex; flex-wrap: wrap; gap: 6px 28px; margin: 12px 0 0; padding: 0 !important; list-style: none; }
.pr-document li { display: flex; align-items: center; gap: 9px; margin: 0 !important; padding: 0 !important; font-size: 19px; }
.pr-document li img { width: 23px; height: 23px; }
.pr-document em {
    align-self: flex-start; padding: 7px 18px; border-radius: 99px; background: var(--button);
    color: var(--ink); font-style: normal; font-weight: 650; font-size: 17px;
}

/* The document card is also a drop area, see apply_page_script() */
.pr-document { transition: border-color .15s, box-shadow .15s; }
.pr-dragging .pr-document { border: 1px dashed #b9ddb0; }
.pr-over .pr-document { border: 1px solid #c3f0ab; box-shadow: var(--shadow), 0 0 0 4px rgba(185, 236, 159, .3); }
.pr-over .st-key-upload [data-testid="stFileUploaderDropzone"] { border-color: #c3f0ab; box-shadow: var(--shadow), 0 0 0 4px rgba(185, 236, 159, .3); }
.pr-over .st-key-replace button:not([kind="minimal"]) { border-color: #c3f0ab !important; }
.stApp:has(.st-key-drop_only [aria-invalid="true"]) .pr-document { padding-bottom: 42px; }
.stApp:has(.st-key-drop_only [aria-invalid="true"]) .pr-document::after {
    content: "Filen kan inte användas. Välj ett annat dokument."; position: absolute; inset: auto 12px 12px;
    text-align: center; font-size: 14px; color: #ffd3c4;
}
:is(.st-key-upload, .st-key-replace):has([data-testid="stFileChips"]) .stAlert { display: none; }  /* One message at a time */
.st-key-drop_only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }

/* Buttons */
.stApp .stButton button, .stApp .stDownloadButton button, [role="dialog"] .stFormSubmitButton button {
    min-height: 60px; border: 1px solid var(--line); border-radius: 20px; background: var(--glass);
    color: var(--cream); box-shadow: 0 8px 20px rgba(0, 12, 8, .28); transition: filter .15s, transform .15s;
}
.stApp .stButton button p, .stApp .stDownloadButton button p { font-size: 18px; }
.stApp .stButton button:hover, .stApp .stDownloadButton button:hover, [role="dialog"] .stFormSubmitButton button:hover {
    filter: brightness(1.08); border-color: #b9ddb0; color: var(--cream);
}
.stApp .stButton button:active, .stApp .stDownloadButton button:active { transform: translateY(1px); }
.stApp button:focus-visible { outline: 3px solid #dff6c9; outline-offset: 3px; }
.stApp .stButton button[kind="primary"], [role="dialog"] .stFormSubmitButton button {
    min-height: 76px; border: 0; border-radius: 99px; background: var(--button); color: var(--ink);
    box-shadow: 0 14px 28px rgba(0, 12, 8, .4), inset 0 1px 0 rgba(255, 255, 255, .55);
}
.stApp .stButton button[kind="primary"]:hover, [role="dialog"] .stFormSubmitButton button:hover { color: var(--ink); }
.stApp .stButton button[kind="primary"] p { font-size: 28px; font-weight: 650; }
.stApp .stButton button[kind="primary"] [data-testid="stIconMaterial"] { font-size: 32px; width: 32px; height: 32px; }
.stApp .stButton button[kind="tertiary"] { min-height: 44px; border: 0; background: none; box-shadow: none; }
.stApp .stButton button[kind="tertiary"] p { text-decoration: underline; text-underline-offset: 4px; }
.st-key-continue, .st-key-back, .st-key-retry { width: 100%; max-width: 480px; margin: 20px auto 0; }

.stApp button:has([data-testid="stIconMaterial"]) span:has(> span [data-testid="stIconMaterial"]) { gap: 8px; }
.stApp button span:has(> [data-testid="stIconMaterial"]) { width: auto; height: auto; }  /* Streamlit's own size is smaller than the icons */
.st-key-response_buttons [data-testid="stIconMaterial"], :is(.st-key-new_analysis, .st-key-back) button[kind="secondary"] [data-testid="stIconMaterial"] { font-size: 23px; width: 23px; height: 23px; }
.stApp :is(.st-key-new_analysis, .st-key-back) button { border-radius: 99px; }
.stApp .st-key-response_buttons .st-key-new_analysis button { border-radius: 20px; }
.st-key-new_analysis, .st-key-back:has(button[kind="secondary"]) { width: 100%; max-width: 480px; margin: 0 auto; }

/* Upload panel: the whole panel is the drop area */
.st-key-upload { max-width: 700px; margin: 0 auto; }
.st-key-upload [data-testid="stFileUploaderDropzone"] {
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 0; height: auto;
    padding: 52px 32px 40px; border: 1px solid var(--line); border-radius: 52px;
    background: var(--glass); box-shadow: var(--shadow); color: var(--cream); cursor: pointer;
}
.st-key-upload [data-testid="stFileUploaderDropzone"]:hover { border-color: #b9ddb0; }
.st-key-upload [data-testid="stFileUploaderDropzone"]::before {
    content: ""; width: 230px; height: 184px; background: UPLOAD_ICON center / contain no-repeat;
    filter: drop-shadow(0 12px 16px rgba(0, 12, 8, .35));
}
.st-key-upload [data-testid="stFileUploaderDropzone"] > span { width: 100%; max-width: 520px; margin-top: 32px; }
.st-key-upload [data-testid="stFileUploaderDropzone"] button:not([kind="minimal"]) {
    width: 100%; min-height: 96px; border: 0; border-radius: 99px; background: var(--button); color: var(--ink);
    box-shadow: 0 14px 28px rgba(0, 12, 8, .4), inset 0 1px 0 rgba(255, 255, 255, .55);
}
.st-key-upload [data-testid="stFileUploaderDropzone"] button:not([kind="minimal"]):hover { filter: brightness(1.06); }
.st-key-upload [data-testid="stFileUploaderDropzone"] button:not([kind="minimal"]) > * { display: none; }
.st-key-upload [data-testid="stFileUploaderDropzone"] button:not([kind="minimal"])::after { content: "Välj dokument"; font-size: 36px; font-weight: 650; }
.st-key-upload [data-testid="stFileUploaderDropzone"]::after { content: "eller dra dokumentet hit."; order: 1; margin-top: 24px; font-size: 25px; }
.st-key-upload [data-testid="stFileUploaderDropzoneInstructions"] { display: none; }
.pr-formats { text-align: center; font-size: 16px; color: #bcd0c0; }

/* Privacy information on the start page */
.st-key-privacy { width: 100%; max-width: 700px; margin: 0 auto; }
.st-key-privacy [data-testid="stExpander"] details {
    border: 1px solid var(--line); border-radius: 20px; background: rgba(9, 40, 30, .38); overflow: hidden;
}
.st-key-privacy summary { padding: 14px 22px; color: #cfdfd2; }
.st-key-privacy summary:hover, .st-key-privacy summary:hover svg { color: var(--mint); }
.st-key-privacy summary:focus-visible { outline: 3px solid #dff6c9; outline-offset: -3px; border-radius: 20px; }
.stApp .st-key-privacy :is(p, li) { font-size: 15px; line-height: 1.5; }
.st-key-privacy summary strong { color: var(--cream); font-weight: 650; }
.st-key-privacy [data-testid="stExpanderDetails"] { color: #cfdfd2; }
.stApp .st-key-privacy ul { margin: 0; padding: 14px 24px 8px 26px; }
.stApp .st-key-privacy li { margin: 0 0 8px; padding: 0; }
.st-key-privacy li::marker, .st-key-privacy li strong { color: BRAND_MIDDLE; }

/* Beta banner at the bottom of the start page */
.pr-beta {
    max-width: 700px; margin: 8px auto 0; padding: 18px 28px; border: 1px solid var(--line); border-radius: 20px;
    background: var(--glass); color: #bcd0c0; text-align: center; font-size: 16px; line-height: 1.5; text-wrap: balance;
}
.pr-beta strong { display: block; margin-bottom: 4px; color: var(--cream); font-weight: 650; }
.pr-beta p { margin: 0; font-size: inherit; }
.stApp .pr-beta a {
    display: inline-flex; align-items: center; min-height: 44px; margin-top: 14px; padding: 0 24px; border: 1px solid var(--line);
    border-radius: 99px; background: var(--glass); color: var(--cream); text-decoration: none; transition: filter .15s;
}
.stApp .pr-beta a:hover { filter: brightness(1.08); border-color: #b9ddb0; }
.stApp .pr-beta a:focus-visible { outline: 3px solid #dff6c9; outline-offset: 3px; }

/* The file row that Streamlit shows during an upload and for a file that is not allowed */
.stFileUploader section > div:has([data-testid="stFileChips"]) { width: 100%; max-width: 520px; margin-top: 24px; }
.st-key-replace .stFileUploader section > div:has([data-testid="stFileChips"]) { margin-top: 0; }
.stFileUploader [data-testid="stFileChips"], .stFileUploader [data-testid="stFileChips"] > div:first-child {
    display: flex; flex-direction: column; flex-wrap: nowrap; gap: 14px; width: 100%; max-width: none; height: auto; max-height: none; overflow: visible;
}
.stFileUploader [data-testid="stFileChips"] > div:first-child > *, .stFileUploader [data-testid="stTooltipErrorHoverTarget"] { width: 100%; max-width: none; }
.stFileUploader [data-testid="stFileChip"] { width: 100%; max-width: none; border-radius: 18px; background: #f9e6df; color: #6b1a10; }
.stFileUploader [data-testid="stFileChip"]:not([aria-invalid="true"]) { background: var(--paper); color: var(--ink); }
.stFileUploader [data-testid="stFileChip"] * { color: inherit; }
.stFileUploader [data-testid="stFileChip"][aria-invalid="true"] [data-testid="stFileChipName"]::after { content: " kan inte användas"; }

/* Replace the document: a secondary button that is also a drop area */
.st-key-replace { width: 100%; max-width: 480px; margin: 0 auto; }
.st-key-replace [data-testid="stFileUploaderDropzone"] {
    display: flex; flex-direction: column; align-items: center; gap: 0; height: auto; padding: 0;
    border: 0; border-radius: 28px; background: none; color: var(--cream); cursor: pointer;
}
.st-key-replace [data-testid="stFileUploaderDropzone"] > span { width: 100%; }
.st-key-replace [data-testid="stFileUploaderDropzone"] button:not([kind="minimal"]) {
    width: 100%; min-height: 60px; border: 1px solid var(--line); border-radius: 99px; background: var(--glass);
    color: var(--cream); box-shadow: 0 8px 20px rgba(0, 12, 8, .28);
}
.st-key-replace [data-testid="stFileUploaderDropzone"] button:not([kind="minimal"]):hover { filter: brightness(1.08); border-color: #b9ddb0; }
.st-key-replace [data-testid="stFileUploaderDropzone"] button:not([kind="minimal"]) > * { display: none; }
.st-key-replace [data-testid="stFileUploaderDropzone"] button:not([kind="minimal"])::after { content: "Välj ett annat dokument"; font-size: 20px; }
.st-key-replace [data-testid="stFileUploaderDropzone"]::after { content: "eller dra ett nytt dokument hit."; order: 1; padding: 14px 0 10px; font-size: 17px; }
.st-key-replace [data-testid="stFileUploaderDropzoneInstructions"] { display: none; }

/* Action cards: an invisible button covers each card */
.st-key-action_grid { display: grid; grid-template-columns: 1fr 1fr; gap: var(--gap); }
.st-key-action_grid > * { width: 100%; min-width: 0; height: 100%; }
[class*="st-key-card_"] { position: relative; height: 100%; }
[class*="st-key-card_"] > .stElementContainer:first-child, [class*="st-key-card_"] .stHtml { height: 100%; }
.pr-action {
    position: relative; height: 100%; padding: 28px 84px 30px 36px; border-radius: 36px; border: 1px solid rgba(160, 212, 150, .5);
    background: var(--glass); box-shadow: var(--shadow); transition: transform .18s, border-color .18s;
}
.pr-action h3 { margin: 18px 0 6px; padding: 0; font: 670 34px/1.2 var(--font); color: var(--cream); letter-spacing: -.01em; }
.pr-action p { margin: 0; font-size: 20px; line-height: 1.4; }
.pr-action > i {
    position: absolute; right: 26px; bottom: 28px; display: grid; place-items: center; width: 40px; height: 40px;
    border-radius: 50%; background: #c3e8a8; color: var(--ink);
}
.pr-action > i img { width: 24px; height: 24px; }
[class*="st-key-action_card_"] { position: absolute; inset: 0; z-index: 2; }
[class*="st-key-action_card_"] .stButton { height: 100%; }
.stApp [class*="st-key-action_card_"] .stButton button { width: 100%; height: 100%; border: 0; border-radius: 36px; background: none; box-shadow: none; }
[class*="st-key-action_card_"] button > * { opacity: 0; }
[class*="st-key-card_"]:hover .pr-action { transform: translateY(-3px); border-color: #c3e8a8; }

/* Result */
.st-key-result_card { position: relative; gap: 16px; padding: 34px 40px 38px; border-radius: 36px; background: linear-gradient(165deg, #faf8ee, #eeefdf); box-shadow: 0 20px 44px rgba(0, 12, 8, .45); color-scheme: light; }
.st-key-result_card, .st-key-result_card * { color: #0b1a13; }
.st-key-result_card [data-testid="stVerticalBlock"] { padding: 0; border: 0; background: none; box-shadow: none; }
.st-key-result_card p, .st-key-result_card li { font-size: 19px; line-height: 1.5; overflow-wrap: anywhere; }
.pr-response section + section { margin-top: 14px; }
.pr-response p { margin: 0; white-space: pre-line; }  /* Keeps the line breaks of a translation */
.st-key-result_card :is(ul, ol) { margin: 0; padding: 0; list-style: none; counter-reset: step; }
.st-key-result_card :is(ul, ol) li { position: relative; min-height: 30px; margin: 0 0 12px; padding: 0; padding-inline-start: 40px; }
.st-key-result_card :is(ul, ol) li::before { position: absolute; top: 1px; inset-inline-start: 0; width: 27px; height: 27px; }
.st-key-result_card ul li::before { content: ""; background: CHECK_BADGE center / contain no-repeat; }
.st-key-result_card ol li::before {
    counter-increment: step; content: counter(step); border-radius: 50%; background: #4f9540; color: #fff;
    text-align: center; font-size: 15px; font-weight: 700; line-height: 27px;
}
.st-key-result_card :is(h1, h2, h3, h4, h5, h6) { margin: 0; padding: 10px 0 8px; font-size: 22px; font-weight: 680; line-height: 1.3; letter-spacing: -.01em; }
.st-key-result_card [hidden] { display: none !important; }
.pr-paper { display: flex; align-items: center; gap: 16px; }
.pr-paper b { flex: 1; font-size: 30px; font-weight: 680; letter-spacing: -.01em; }
.pr-paper img { width: 38px; height: 38px; }
.st-key-response_buttons { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-top: 8px; }
.st-key-response_buttons > * { width: 100%; min-width: 0; }

/* Loading and messages */
.st-key-loading { padding: 44px 32px; border-radius: 32px; border: 1px solid var(--line); background: var(--glass); box-shadow: var(--shadow); }
.st-key-loading .stSpinner { width: 100%; }
.stApp .stSpinner > div { width: 100%; justify-content: center; color: var(--cream); font-size: 20px; }
.stApp .stSpinner i, .stApp .stSpinner [data-testid="stSpinnerIcon"] { border-color: #b9ec9f rgba(185, 236, 159, .25) rgba(185, 236, 159, .25) !important; }
[data-testid="stAlertContainer"] { border-radius: 20px; background: #f9e6df; }
[data-testid="stAlertContainer"], [data-testid="stAlertContainer"] * { color: #6b1a10; }

/* Dialogs */
div:has(> [role="dialog"]) { border-radius: 32px !important; background: transparent !important; }
[role="dialog"] .stSelectbox [role="group"], [role="dialog"] .stTextArea div:has(> textarea) { border-color: #a9e08f !important; }
[role="dialog"] { border: 1px solid var(--line); border-radius: 32px !important; background: linear-gradient(160deg, #1b4a36, #08291e) !important; color: var(--cream); color-scheme: dark; }
[role="dialog"] h2, [role="dialog"] h2 *, [role="dialog"] label, [role="dialog"] label *, [role="dialog"] > button { color: var(--cream) !important; }
[role="dialog"] [data-testid="stForm"] { padding: 0; border: 0; }
[role="dialog"] input, [role="dialog"] textarea { color: var(--ink) !important; -webkit-text-fill-color: var(--ink); caret-color: var(--ink); font-size: 18px; }
[role="dialog"] input::placeholder, [role="dialog"] textarea::placeholder { color: #5a6f63 !important; -webkit-text-fill-color: #5a6f63; }
[role="dialog"] [data-baseweb], [role="dialog"] .stSelectbox [role="group"], [role="dialog"] .stTextArea div:has(> textarea), [role="dialog"] textarea { background-color: var(--paper) !important; }
[role="dialog"] .stTextArea div:has(> textarea), [role="dialog"] .stSelectbox [role="group"] { border-radius: 14px; overflow: hidden; }
[role="dialog"] textarea { border-radius: 12px; }
[role="dialog"] label p { font-size: 17px; }
[role="dialog"] .stSelectbox svg { color: var(--ink); }
[role="dialog"] .stFormSubmitButton button { min-height: 62px; }
[role="dialog"] .stFormSubmitButton button p { font-size: 22px; font-weight: 650; }
[role="dialog"] [data-testid="InputInstructions"] { display: none; }
[role="dialog"] .stTextArea[data-left]::after { font-family: var(--font); content: attr(data-left); display: block; margin-top: 8px; text-align: right; font-size: 15px; color: #d6e8d0; }

@media (max-width: 640px) {
    :root { --gap: 16px; }
    [data-testid="stMainBlockContainer"] { padding: 28px 18px 96px; }
    .pr-brand img { width: 60px; height: 60px; }
    .pr-brand div { margin-top: 6px; font-size: 18px; }
    .pr-brand h1 { font-size: 22px; }
    .pr-brand.large img { width: 76px; height: 76px; }
    .stApp::before, .stApp::after { width: 104px; }
    .pr-steps li { font-size: 12px; white-space: nowrap; }
    .pr-heading h2 { font-size: 31px; }
    .pr-heading img { width: 110px; height: 10px; margin-top: 10px; }
    .pr-heading.hello h2 { font-size: 54px; }
    .pr-heading.hello img { width: 130px; }
    .pr-heading p { font-size: 24px; }
    .pr-result-head { gap: 16px; }
    .pr-result-head .pr-icon { width: 60px; height: 60px; border-radius: 16px; }
    .pr-result-head .pr-icon img { width: 36px; height: 36px; }
    .pr-result-head h2 { font-size: clamp(25px, 8vw, 29px); }
    .pr-result-head p { font-size: 16px; }
    .pr-document { gap: 14px; padding: 20px 16px; border-radius: 26px; }
    .pr-document > img { width: 54px; height: 65px; }
    .pr-document > div { padding-left: 14px; }
    .pr-document strong { font-size: 21px; }
    .pr-document ul { gap: 4px 10px; margin-top: 8px; }
    .pr-document li { gap: 3px; font-size: 14px; }
    .pr-document li img { width: 15px; height: 15px; }
    .pr-document em { position: absolute; top: 16px; right: 16px; padding: 5px 14px; font-size: 14px; }
    .pr-document:has(em) strong { padding-right: 104px; }
    .st-key-upload [data-testid="stFileUploaderDropzone"] { padding: 36px 20px 30px; border-radius: 36px; }
    .st-key-upload [data-testid="stFileUploaderDropzone"]::before { width: 150px; height: 120px; }
    .st-key-upload [data-testid="stFileUploaderDropzone"] > span { margin-top: 24px; }
    .st-key-upload [data-testid="stFileUploaderDropzone"] button:not([kind="minimal"]) { min-height: 68px; }
    .st-key-upload [data-testid="stFileUploaderDropzone"] button:not([kind="minimal"])::after { font-size: 25px; }
    .st-key-upload [data-testid="stFileUploaderDropzone"]::after { margin-top: 18px; font-size: 18px; }
    .pr-beta { padding: 14px 18px; font-size: 14px; }
    .st-key-privacy summary { padding: 12px 16px; }
    .stApp .st-key-privacy ul { padding: 12px 16px 6px 20px; }
    .stApp .st-key-privacy :is(p, li) { font-size: 14px; }
    .pr-action { padding: 18px 16px 62px; border-radius: 26px; }
    .pr-action .pr-icon { width: 58px; height: 50px; border-radius: 14px; }
    .pr-action .pr-icon img { width: 34px; height: 34px; }
    .pr-action h3 { margin-top: 12px; font-size: 21px; }
    .pr-action p { font-size: 15px; }
    .pr-action > i { right: 16px; bottom: 16px; width: 32px; height: 32px; }
    .pr-action > i img { width: 20px; height: 20px; }
    .stApp .stButton button[kind="primary"] { min-height: 64px; }
    .stApp .stButton button[kind="primary"] p { font-size: 23px; }
    .st-key-continue, .st-key-back, .st-key-retry { margin-top: 10px; }
    .st-key-result_card { padding: 24px 20px 26px; border-radius: 28px; }
    .st-key-result_card p, .st-key-result_card li { font-size: 17px; }
    .pr-paper b { font-size: 24px; }
    .pr-paper img { width: 30px; height: 30px; }
    .st-key-response_buttons { grid-template-columns: 1fr 1fr; gap: 12px; }
}
@media (prefers-reduced-motion: reduce) { .stApp *, .stApp { transition: none !important; } }
"""


def apply_design() -> None:
    css = CSS
    for name, value in {"LEAVES_TOP": LEAVES_TOP, "LEAVES_BOTTOM": LEAVES_BOTTOM,
                        "UPLOAD_ICON": UPLOAD_ICON, "CHECK_BADGE": CHECK_BADGE, "BRAND_LIGHT": BRAND_GREEN[0],
                        "BRAND_MIDDLE": BRAND_GREEN[1], "BRAND_DARK": BRAND_GREEN[2]}.items():
        css = css.replace(name, value)
    st.html(f"<style>{css}</style>")


def apply_app_icons() -> None:
    """Add the icons and the web manifest to the page head. Streamlit has no setting for them."""
    if not st.get_option("server.enableStaticServing"):
        return  # Without .streamlit/config.toml the page still gets its icon from set_page_config().
    st.html(
        """<script>
if (!document.querySelector("link[data-pixelroom]")) {
  const script = document.querySelector('script[src*="static/js/"]');
  const base = new URL("../../app/static/", script ? script.src : new URL("static/js/x", document.baseURI));
  const add = (tag, values) => {
    const element = document.createElement(tag);
    for (const [name, value] of Object.entries(values)) element.setAttribute(name, value);
    element.setAttribute("data-pixelroom", "");
    document.head.append(element);
  };
  add("link", { rel: "icon", href: base + "favicon.ico", sizes: "16x16 32x32 48x48", type: "image/x-icon" });
  for (const size of [16, 32, 48])
    add("link", { rel: "icon", href: base + `favicon-${size}.png`, sizes: `${size}x${size}`, type: "image/png" });
  for (const size of [192, 512])
    add("link", { rel: "icon", href: base + `icon-${size}.png`, sizes: `${size}x${size}`, type: "image/png" });
  add("link", { rel: "apple-touch-icon", href: base + "apple-touch-icon-180.png", sizes: "180x180" });
  add("link", { rel: "manifest", href: base + "manifest.json" });
  add("meta", { name: "theme-color", content: "#0B3324" });
}
</script>""",
        unsafe_allow_javascript=True,
    )


PAGE_SCRIPT = """<script>
if (!window.pixelroom) {
  window.pixelroom = true;
  const root = document.documentElement, texts = TEXTS;
  root.lang = "sv";

  // Drag and drop. A file dropped on the page goes to the upload area of that page, so a drop and
  // the button end in the same place. Where the upload area is hidden, only the document card counts.
  const zone = (target) => {
    const area = document.querySelector('[data-testid="stFileUploaderDropzone"]');
    const hidden = area && area.closest(".st-key-drop_only");
    return area && (!hidden || (target instanceof Element && target.closest(".pr-document"))) ? area : null;
  };
  const hasFiles = (event) => event.dataTransfer && [...event.dataTransfer.types].includes("Files");
  const mark = (dragging, over) => { root.classList.toggle("pr-dragging", dragging); root.classList.toggle("pr-over", over); };
  for (const name of ["dragenter", "dragover"])
    document.addEventListener(name, (event) => {
      if (event.pixelroom || !hasFiles(event)) return;
      event.preventDefault();  // Otherwise the browser leaves the app and opens the file.
      const area = zone(event.target);
      event.dataTransfer.dropEffect = area ? "copy" : "none";
      mark(Boolean(document.querySelector('[data-testid="stFileUploaderDropzone"]')), Boolean(area));
    }, true);
  document.addEventListener("dragleave", (event) => { if (!event.pixelroom && !event.relatedTarget) mark(false, false); }, true);
  document.addEventListener("drop", (event) => {
    if (event.pixelroom || !hasFiles(event)) return;
    event.preventDefault(); event.stopPropagation(); mark(false, false);
    const area = zone(event.target), file = event.dataTransfer.files[0];
    if (!area || !file) return;
    const data = new DataTransfer();
    data.items.add(file);
    const copy = new DragEvent("drop", { bubbles: true, cancelable: true, dataTransfer: data });
    copy.pixelroom = true;
    area.dispatchEvent(copy);
  }, true);

  // The question box: say how many characters are left, but only near the limit.
  const count = (event) => {
    const box = event.target, field = box.closest && box.closest('[role="dialog"] .stTextArea');
    if (!field) return;
    box.maxLength = MAX_QUESTION;
    const left = MAX_QUESTION - box.value.length;
    if (left <= 100) field.dataset.left = left === 1 ? "1 tecken kvar" : `${Math.max(left, 0)} tecken kvar`;
    else delete field.dataset.left;
  };
  document.addEventListener("focusin", count);
  document.addEventListener("input", count);

  // Swedish for the few texts that Streamlit writes itself. Texts from the document are never touched.
  const swedish = (text) => {
    const [, start, label, end] = text.match(/^(\\s*)([^]*?)(\\s*:?\\s*)$/), found = texts[label.toLowerCase()];
    if (found) return start + found + end;
    if (/files are not allowed/.test(text)) return "Filtypen stöds inte.";
    if (/^(Error: *)?File must be .* or smaller/.test(text)) return "Filen är för stor.";
    const options = text.match(/^(\\d+) options? available[.](.*)$/);  // Read aloud by screen readers.
    if (options) return `${options[1]} alternativ.${options[2]}`;
    return /^Remove /.test(text) ? text.replace("Remove", "Ta bort") : null;
  };
  const own = ".st-key-result_card, .pr-document, .pr-result-head, .pr-heading, textarea, input, script, style";
  const visit = (node) => {
    if (node.nodeType === Node.TEXT_NODE) {
      if (!node.parentElement || node.data.length > 200 || !node.data.trim() || node.parentElement.closest(own)) return;
      const text = swedish(node.data);
      if (text && text !== node.data) node.data = text;
    } else if (node.nodeType === Node.ELEMENT_NODE) {
      if (node.closest(".st-key-result_card")) return;
      for (const name of ["aria-label", "title"]) {
        const text = node.hasAttribute(name) && swedish(node.getAttribute(name));
        if (text) node.setAttribute(name, text);
      }
      node.childNodes.forEach(visit);
    }
  };
  // Hide the first heading of a response when it only repeats the title, also in the language of a translation.
  const hideRepeated = () => {
    const paper = document.querySelector(".st-key-result_card .pr-paper[data-repeated]");
    const heading = paper && paper.closest(".st-key-result_card").querySelector("h1, h2, h3, h4, h5, h6");
    const plain = (text) => text.trim().replace(/:$/, "").toLowerCase();
    if (heading && !heading.hidden && plain(heading.textContent) === plain(paper.dataset.repeated)) heading.hidden = true;
  };
  visit(document.body);
  hideRepeated();
  new MutationObserver((changes) => {
    hideRepeated();
    for (const change of changes)
      if (change.type === "childList") change.addedNodes.forEach(visit);
      else visit(change.target);
  }).observe(document.body, { subtree: true, childList: true, characterData: true });
}
</script>"""
SYSTEM_TEXTS = {
    "Close": "Stäng", "Dismiss": "Stäng", "Open": "Öppna", "Clear value": "Rensa", "Clear": "Rensa",
    "No results": "Inga träffar", "Add files": "Välj fil", "file upload": "Välj dokument", "Upload": "Välj dokument",
    "Browse files": "Välj dokument", "Connection error": "Anslutningen bröts", "Loading...": "Laddar …", "Error": "Fel",
    "Drag and drop a file here": "Släpp filen här", "Skip to main content": "Hoppa till innehållet",
}


def apply_page_script() -> None:
    """Drag and drop on the whole document card, the character counter and Swedish labels."""
    texts = {english.lower(): swedish for english, swedish in SYSTEM_TEXTS.items()}
    script = PAGE_SCRIPT.replace("TEXTS", json.dumps(texts, ensure_ascii=False)).replace("MAX_QUESTION", str(MAX_QUESTION))
    st.html(script, unsafe_allow_javascript=True)


# --------------------------------------------------------------------------
# Reusable parts of the screens
# --------------------------------------------------------------------------

def picture(svg: str, alt: str = "") -> str:
    """Turn an SVG into an image. st.html() removes SVG that is written directly in the page."""
    svg = svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    return f'<img alt="{alt}" src="data:image/svg+xml,{quote(svg)}">'


def icon(name: str, color: str = "#0d3b28", width: float = 2) -> str:
    return picture(
        f'<svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round"'
        f' stroke-linejoin="round">{ICONS[name]}</svg>'
    )


SWOOSH = picture(
    '<svg viewBox="0 0 170 14" preserveAspectRatio="none"><path d="M4 10Q85-2 166 9" fill="none"'
    ' stroke="#93d08a" stroke-width="5" stroke-linecap="round"/></svg>'
)
SPARKLES = picture(
    '<svg viewBox="0 0 24 24" fill="#14513a"><path d="M9 4c1 5 3 7 8 8-5 1-7 3-8 8-1-5-3-7-8-8 5-1 7-3 8-8z'
    'M19 2c.4 2.3 1.2 3.1 3.5 3.500C20.2 5.9 19.4 6.7 19 9c-.4-2.3-1.2-3.1-3.5-3.5'
    'C17.8 5.1 18.6 4.3 19 2zM19 15c.4 2.3 1.2 3.1 3.5 3.5-2.3.4-3.1 1.2-3.5 3.5'
    '-.4-2.3-1.2-3.1-3.5-3.5 2.3-.4 3.1-1.2 3.5-3.500z"/></svg>'
)
LOGO = f'<img alt="PixelRoomDesign" src="data:image/svg+xml,{quote(LOGO_FILE.read_text(encoding="utf-8"))}">'


def show_brand(large: bool = False) -> None:
    st.html(
        f'<div class="pr-brand{" large" if large else ""}">{LOGO}'
        '<div>PixelRoomDesign</div><h1>AI Document Assistant</h1></div>'
    )


def show_privacy_info() -> None:
    with st.container(key="privacy"), st.expander(PRIVACY_TITLE):
        st.markdown(PRIVACY_TEXT)


def show_beta_banner() -> None:
    stage = APP_VERSION.partition(" ")[2]  # "Beta Preview"
    # Line breaks in a mailto link must be CRLF.
    body = quote(FEEDBACK_TEXT.replace("\n", "\r\n"))
    link = f"mailto:{FEEDBACK_EMAIL}?subject={quote(FEEDBACK_SUBJECT)}&body={body}"
    st.html(
        f'<div class="pr-beta"><strong>🧪 {escape(stage)}</strong>'
        '<p>Tack för att du hjälper oss att testa AI Document Assistant.</p>'
        '<p>Om du upptäcker ett fel eller har ett förbättringsförslag uppskattar vi din återkoppling.</p>'
        f'<a href="{escape(link)}">💬 Skicka feedback</a></div>'
    )


def show_steps(current: int, total: int) -> None:
    items = ""
    for number, label in enumerate(STEPS[:total], start=1):
        done = number < current
        items += (
            f'<li{"" if done else " aria-current=step"}><span>{icon("check", width=3) if done else number}</span>{label}</li>'
        )
    st.html(f'<ol class="pr-steps">{items}</ol>')


def show_heading(title: str, subtitle: str = "", kind: str = "") -> None:
    text = f"<p>{escape(subtitle)}</p>" if subtitle else ""
    st.html(f'<div class="pr-heading {kind}"><h2>{escape(title)}</h2>{SWOOSH}{text}</div>')


def show_document_card(info: dict, action: str = "") -> None:
    facts = "".join(f'<li>{icon("check", "#a3dc8d", 2.6)}{escape(fact)}</li>' for fact in info["facts"])
    badge = f"<em>{escape(action)}</em>" if action else ""
    kind = info["type"]
    color = {"PDF": "#d8342a", "DOCX": "#2b6cb8"}.get(kind, "#4f8f45")
    file_icon = picture(
        '<svg viewBox="0 0 100 120">'
        '<path d="M10 0h48l42 40v70a10 10 0 0 1-10 10H10a10 10 0 0 1-10-10V10A10 10 0 0 1 10 0z" fill="#efeeea"/>'
        '<path d="M58 0v30a10 10 0 0 0 10 10h32z" fill="#cfcfc9"/>'
        f'<rect x="12" y="62" width="76" height="42" rx="8" fill="{color}"/><text x="50" y="92" text-anchor="middle"'
        f' font-family="Arial, sans-serif" font-weight="700" font-size="{26 if len(kind) < 4 else 21}" fill="#fff">'
        f'{escape(kind)}</text></svg>'
    )
    st.html(
        f'<div class="pr-document">{file_icon}<div><strong>{escape(info["name"])}</strong><ul>{facts}</ul></div>'
        f'{badge}</div>'
    )


def show_action_card(action: str) -> bool:
    """Show one large card and tell whether it was clicked."""
    look = ACTIONS[action]
    slug = look["icon"]
    with st.container(key=f"card_{slug}"):
        st.html(
            f'<div class="pr-action"><div class="pr-icon">{icon(slug)}</div><h3>{look["title"]}</h3>'
            f'<p>{look["text"]}</p><i>{icon("arrow")}</i></div>'
        )
        return st.button(look["title"], key=f"action_card_{slug}", width="stretch")


BROWSER_BUTTON = st.components.v2.component(
    "pixelroom_copy_share",
    html='<button type="button"><svg viewBox="0 0 24 24" aria-hidden="true"></svg><span aria-live="polite"></span></button>',
    css="""
button { box-sizing: border-box; display: flex; align-items: center; justify-content: center; gap: 8px; width: 100%;
    height: 60px; padding: 0 8px; border: 1px solid rgba(190, 222, 190, .32); border-radius: 20px; cursor: pointer;
    color: #fbf8ef; background: linear-gradient(155deg, rgba(104, 158, 118, .38), rgba(38, 82, 60, .34) 38%, rgba(9, 40, 30, .52));
    box-shadow: 0 8px 20px rgba(0, 12, 8, .28); font: 400 18px "SF Pro Display", -apple-system, BlinkMacSystemFont,
    "Segoe UI Variable Display", "Segoe UI", Inter, Roboto, "Helvetica Neue", Arial, sans-serif; }
button:hover { filter: brightness(1.08); border-color: #b9ddb0; }
button:focus-visible { outline: 3px solid #dff6c9; outline-offset: 3px; }
svg { width: 21px; height: 21px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
""",
    js="""
const icons = {
  copy: '<rect x="8" y="8" width="13" height="13" rx="2.5"/><path d="M16 8V5.500A2.5 2.5 0 0 0 13.5 3h-8A2.5 2.5 0 0 0 3 5.500v8A2.5 2.5 0 0 0 5.5 16H8"/>',
  share: '<circle cx="18" cy="5" r="2.6"/><circle cx="6" cy="12" r="2.6"/><circle cx="18" cy="19" r="2.6"/><path d="M8.3 10.700l7.4-4.400M8.3 13.300l7.4 4.4"/>',
};
async function copy(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch (error) { /* Older or http pages */ }
  const area = document.createElement("textarea");
  area.value = text; area.style.position = "fixed"; area.style.opacity = "0";
  document.body.append(area); area.select();
  const done = document.execCommand("copy"); area.remove(); return done;
}
export default function ({ data, parentElement }) {
  const button = parentElement.querySelector("button"), label = button.querySelector("span");
  button.querySelector("svg").innerHTML = icons[data.kind];
  label.textContent = data.label;
  let timer;
  const say = (message) => {
    clearTimeout(timer); label.textContent = message;
    timer = setTimeout(() => { label.textContent = data.label; }, 2500);
  };
  button.onclick = async () => {
    if (data.kind === "share" && navigator.share) {
      try { await navigator.share({ title: data.title, text: data.text }); return; }
      catch (error) { if (["AbortError", "InvalidStateError"].includes(error.name)) return; }
    }
    // No share menu, or it refused the text: the user still gets the text to paste.
    say(await copy(data.text) ? "Kopierat" : "Använd Spara");
  };
  return () => clearTimeout(timer);
}
""",
)


def show_browser_button(kind: str, label: str, title: str, text: str) -> None:
    """Copy or share the text. Without a share menu in the browser, Share copies the text."""
    BROWSER_BUTTON(data={"kind": kind, "label": label, "title": title, "text": text}, key=f"browser_{kind}")


# --------------------------------------------------------------------------
# Session and navigation
# --------------------------------------------------------------------------
# st.session_state holds, until the user uploads another document or chooses "Ny analys":
#   document   what load_document() returned, with the content that the AI reads
#   file_info  name, type, pages and language for the document card
#   request    the latest action, and response its result

def go_to(screen: str) -> None:
    st.switch_page(SCREENS[screen])


def require(*names: str) -> None:
    """Go to the right step when a screen is opened without the data it needs."""
    if "document" not in st.session_state:
        go_to("welcome")
    if any(name not in st.session_state for name in names):
        go_to("actions")


def word_page_count(data: bytes) -> int | None:
    """Read the number of pages that Word saved in the file. Other programs often leave it out."""
    with ZipFile(BytesIO(data)) as archive:
        properties = archive.read("docProps/app.xml").decode("utf-8", "ignore")
    numbers = {name: int(value) for name, value in re.findall(r"<(Pages|Words)>(\d+)<", properties)}
    return numbers.get("Pages") if numbers.get("Words") else None  # Without words the values are only a template.


def describe_file(document, name: str, data: bytes) -> dict:
    """Collect what the document card shows: length, language and type. An unknown fact is never shown."""
    def known(*fields: str):
        values = (getattr(document, field, None) for field in fields)
        return next((value for value in values if value and str(value).strip().lower() not in MISSING), None)

    kind = Path(name).suffix.lstrip(".").upper()
    pages = known("page_count", "pages", "num_pages", "n_pages", "pages_count")
    if isinstance(pages, (list, tuple)):
        pages = len(pages)
    number = re.search(r"\d+", str(pages or ""))
    pages = int(number[0]) if number else None
    language = known("language", "language_name", "detected_language", "lang")
    text = known("text", "content", "full_text")
    try:  # The card is only information. The document itself is already loaded.
        if kind == "PDF" and not (pages and (language or text)):
            from pypdf import PdfReader

            reader = PdfReader(BytesIO(data))
            pages = pages or len(reader.pages)
            text = text or "\n".join(page.extract_text() for page in reader.pages[:3])
        elif kind == "DOCX":
            if not (language or text):
                from docx import Document as WordDocument

                text = "\n".join(paragraph.text for paragraph in WordDocument(BytesIO(data)).paragraphs)
            pages = pages or word_page_count(data)
        elif kind == "TXT":
            text = text or data.decode("utf-8", "ignore")
    except Exception as error:
        log_error(log, "Some facts about the document are missing", error, logging.INFO)
    if not language and isinstance(text, str) and len(text.strip()) > 20:
        try:
            from langdetect import DetectorFactory, detect

            DetectorFactory.seed = 0
            language = detect(text[:5000])
        except Exception as error:
            log_error(log, "The language could not be detected", error, logging.INFO)

    if kind == "TXT":
        length = "Textfil"
    elif pages:
        length = "1 sida" if pages == 1 else f"{pages} sidor"
    else:
        length = {"DOCX": "Word-dokument", "PDF": "PDF-dokument"}.get(kind, "Dokument")
    facts = [length, swedish_language(str(language)) if language else None, kind]
    return {"name": name, "type": kind, "facts": [fact for fact in facts if fact]}


def save_document(document, name: str, data: bytes) -> None:
    """Replace the document in the session. There is only ever one."""
    for old in ("request", "response"):
        st.session_state.pop(old, None)
    st.session_state.document = document
    st.session_state.file_info = describe_file(document, name, data)


def show_upload_error() -> None:
    if error := st.session_state.pop("upload_error", None):
        st.error(error)


def receive_document(area: str) -> bool:
    """Show an upload area and tell whether it gave a new document. A file that fails changes nothing.

    Every way to choose a document ends here: the buttons, and a file dropped on the area or the card.
    """
    # A new key gives an empty upload area after each file, so the next one can be chosen at once.
    attempt = st.session_state.setdefault("upload_attempt", 0)
    with st.container(key=area):
        show_upload_error()
        uploaded = st.file_uploader(
            "Välj dokument", key=f"{area}_file_{attempt}", type=list(FILE_TYPES),
            max_upload_size=MAX_FILE_MB, label_visibility="collapsed",
        )
    if uploaded is None:
        return False
    st.session_state.upload_attempt = attempt + 1
    data = uploaded.getvalue()
    try:
        with st.spinner("Läser dokumentet"):
            document = load_document(uploaded.name, data)
            save_document(document, uploaded.name, data)
    except DocumentError as error:
        st.session_state.upload_error = swedish_error(error, DOCUMENT_ERRORS, DOCUMENT_ERROR)
    except Exception as error:
        log_error(log, "The document could not be loaded", error)
        st.session_state.upload_error = DOCUMENT_ERROR
    else:
        return True
    st.rerun()


def start_request(action: str, detail: str = "") -> None:
    st.session_state.request = Request(action, detail)
    st.session_state.pop("response", None)
    go_to("response")


# --------------------------------------------------------------------------
# Screens
# --------------------------------------------------------------------------

def show_upload_page() -> None:
    show_brand(large=True)
    show_heading("Hej!", "Vad vill du göra idag?", kind="hello")
    if receive_document(area="upload"):
        go_to("document")
    formats = ", ".join(str(kind).lstrip(".").upper() for kind in FILE_TYPES)
    st.html(f'<div class="pr-formats">{escape(formats)} · högst {MAX_FILE_MB} MB</div>')
    show_privacy_info()
    show_beta_banner()


def show_document_page() -> None:
    require("document")
    show_brand()
    show_heading("Dokument uppladdat")
    show_document_card(st.session_state.file_info)
    if st.button("Fortsätt", key="continue", type="primary", icon=":material/arrow_forward:",
                 icon_position="right", width="stretch"):
        go_to("actions")
    if receive_document(area="replace"):
        st.rerun()  # Show the new document on this same page.


def show_action_page() -> None:
    require("document")
    show_brand()
    show_steps(current=3, total=3)
    show_heading("Vad vill du göra med dokumentet?")
    show_document_card(st.session_state.file_info)
    selected = None
    with st.container(key="action_grid"):
        for action in ACTIONS:
            if show_action_card(action):
                selected = action
    if receive_document(area="replace"):
        st.rerun()  # Show the new document on this same page.
    if selected == "Translate":
        translate_dialog()
    elif selected == "Ask Questions":
        question_dialog()
    elif selected:
        start_request(selected)


@st.dialog("Översätt")
def translate_dialog() -> None:
    with st.form("translate_form"):
        language = st.selectbox("Översätt till", TARGET_LANGUAGES, index=None, placeholder="Välj språk",
                                format_func=lambda name: swedish_language(str(name)))
        submitted = st.form_submit_button("Översätt", type="primary", width="stretch")
    if submitted and language:
        start_request("Translate", language)
    elif submitted:
        st.error("Välj ett språk först.")


@st.dialog("Fråga dokumentet")
def question_dialog() -> None:
    with st.form("question_form"):
        question = st.text_area("Din fråga", placeholder="Till exempel: När måste jag svara?", max_chars=MAX_QUESTION)
        submitted = st.form_submit_button("Fråga", type="primary", width="stretch")
    if submitted and question.strip():
        start_request("Ask Questions", question.strip())
    elif submitted:
        st.error("Skriv en fråga först.")


def show_result_page() -> None:
    require("document", "request")
    document, request = st.session_state.document, st.session_state.request
    look = ACTIONS[request.action]
    detail = request.detail
    if request.action == "Translate":
        detail = swedish_language(detail)
        detail = detail[:1].lower() + detail[1:]  # Keeps the capital letter in "portugisiska (Brasilien)"
    show_brand()
    show_steps(current=4, total=4)
    # "Här är ..." would be wrong before there is a result. The question is always right to show.
    ready = "response" in st.session_state or request.action == "Ask Questions"
    intro = f'<p>{escape(look["intro"].replace("{detail}", detail))}</p>' if ready else ""
    st.html(
        f'<div class="pr-result-head"><div class="pr-icon">{icon(look["icon"])}</div><div><h2>{look["result"]}</h2>'
        f'{intro}</div></div>'
    )
    show_document_card(st.session_state.file_info, look["title"])
    show_upload_error()  # The upload area is hidden on this page.

    if "response" not in st.session_state:
        try:
            with st.container(key="loading"), st.spinner("Arbetar med dokumentet. Det kan ta en minut."):
                st.session_state.response = run_request(document, request)
        except Exception as error:
            if isinstance(error, AIError):
                log_error(log, "Anthropic request failed", error, logging.WARNING)
                st.error(str(error))  # assistant.ai words these in Swedish.
            else:
                log_error(log, "The analysis failed", error)
                st.error(AI_ERROR)
            st.button("Försök igen", key="retry", type="primary", width="stretch")
            show_back_button("secondary", on_click=cancel_request)
            show_new_analysis_button()
            return
        st.rerun()

    response = st.session_state.response
    # A translation is for someone who reads that language, so its own title is in that language too.
    heading = ui.section_titles(response)["translation"] if request.action == "Translate" else look["result"]
    title = f"{heading}: {document.name}"
    text = ui.response_text(title, response)
    # apply_page_script() hides the first heading of the response when it only repeats the title above it.
    with st.container(key="result_card"):
        st.html(f'<div class="pr-paper" data-repeated="{escape(heading)}">{icon("lines", "#14513a")}<b>{look.get("card", look["result"])}</b>'
                f'{SPARKLES}</div>')
        ui.response_card(response)
    with st.container(key="response_buttons"):
        show_browser_button("copy", "Kopiera", title, text)
        st.download_button(
            "Spara",
            text.encode("utf-8-sig"),
            file_name=f"{Path(document.name).stem} - {look['result']}.txt",
            mime="text/plain",
            key="save",
            icon=":material/download:",
            on_click="ignore",
            width="stretch",
        )
        show_browser_button("share", "Dela", title, text)
        show_new_analysis_button()
    show_back_button("primary")
    # A file dropped on the document card replaces the document here too. The result belongs to the old one.
    if receive_document(area="drop_only"):
        go_to("actions")


def cancel_request() -> None:
    """Forget a request that failed, but keep the document. Without a request, require() goes to the actions."""
    for name in ("request", "response"):
        st.session_state.pop(name, None)


def show_back_button(kind: str, on_click=None) -> None:
    """Choose another action for the same document. The document stays in the session."""
    if st.button("Tillbaka", key="back", type=kind, icon=":material/arrow_back:", width="stretch", on_click=on_click):
        go_to("actions")


def clear_session() -> None:
    """Remove the document, its text and the response from the session."""
    for name in list(st.session_state):
        if name != "upload_attempt":  # Only a counter. It gives the next upload area a new, empty key.
            del st.session_state[name]


def show_new_analysis_button() -> None:
    """Start over from step 1. Nothing about the old document stays in the session."""
    # The callback runs before the page does. The page then has no document to send to the AI, and require()
    # goes to the start page. With "if st.button(...)" the page would first repeat a request that failed.
    st.button("Ny analys", key="new_analysis", icon=":material/refresh:", width="stretch", on_click=clear_session)


# --------------------------------------------------------------------------
# App
# --------------------------------------------------------------------------

st.set_page_config(page_title=APP_TITLE, page_icon=str(STATIC / "favicon-32.png"), layout="centered")
apply_design()
apply_app_icons()
apply_page_script()

# Separate pages make the browser's Back button work between the four screens.
SCREENS = {
    "welcome": st.Page(show_upload_page, title=APP_TITLE, url_path="welcome", default=True),
    "document": st.Page(show_document_page, title=APP_TITLE, url_path="document"),
    "actions": st.Page(show_action_page, title=APP_TITLE, url_path="actions"),
    "response": st.Page(show_result_page, title=APP_TITLE, url_path="response"),
}
st.navigation(list(SCREENS.values()), position="hidden").run()
