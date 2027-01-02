"""Read uploaded documents and describe them for the document card."""

import logging
import re
import zipfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from docx import Document as open_docx
from docx.table import Table
from langdetect import DetectorFactory, LangDetectException, detect
from pypdf import PdfReader
from pypdf import __version__ as pypdf_version

log = logging.getLogger(__name__)

DetectorFactory.seed = 0  # Same text, same detected language.

FILE_TYPES = {"pdf": "PDF document", "docx": "Word document", "txt": "Text file"}
MAX_FILE_MB = 20
LONG_DOCUMENT = 400_000  # Characters. The user is asked before a longer document is used.
UNKNOWN = "Not available"

LANGUAGES = {
    "af": "Afrikaans", "ar": "Arabic", "bg": "Bulgarian", "bn": "Bengali",
    "ca": "Catalan", "cs": "Czech", "cy": "Welsh", "da": "Danish",
    "de": "German", "el": "Greek", "en": "English", "es": "Spanish",
    "et": "Estonian", "fa": "Persian", "fi": "Finnish", "fr": "French",
    "gu": "Gujarati", "he": "Hebrew", "hi": "Hindi", "hr": "Croatian",
    "hu": "Hungarian", "id": "Indonesian", "it": "Italian", "ja": "Japanese",
    "kn": "Kannada", "ko": "Korean", "lt": "Lithuanian", "lv": "Latvian",
    "mk": "Macedonian", "ml": "Malayalam", "mr": "Marathi", "ne": "Nepali",
    "nl": "Dutch", "no": "Norwegian", "pa": "Punjabi", "pl": "Polish",
    "pt": "Portuguese", "ro": "Romanian", "ru": "Russian", "sk": "Slovak",
    "sl": "Slovenian", "so": "Somali", "sq": "Albanian", "sv": "Swedish",
    "sw": "Swahili", "ta": "Tamil", "te": "Telugu", "th": "Thai",
    "tl": "Tagalog", "tr": "Turkish", "uk": "Ukrainian", "ur": "Urdu",
    "vi": "Vietnamese", "zh-cn": "Chinese (Simplified)",
    "zh-tw": "Chinese (Traditional)",
}


class DocumentError(Exception):
    """A problem with the file. The message is the name of a text below "errors.document" in languages/."""


@dataclass(frozen=True)
class Document:
    name: str
    file_type: str
    language: str
    pages: str
    size: str
    text: str

    @property
    def is_long(self) -> bool:
        return len(self.text) > LONG_DOCUMENT


def load_document(name: str, data: bytes) -> Document:
    """Turn an uploaded file into a Document, or raise DocumentError."""
    extension = Path(name).suffix.lower().lstrip(".")
    if extension not in FILE_TYPES:
        raise DocumentError("unsupported")
    if not data:
        raise DocumentError("empty")
    if len(data) > MAX_FILE_MB * 1024 * 1024:
        raise DocumentError("too_large")

    readers = {"pdf": _read_pdf, "docx": _read_docx, "txt": _read_txt}
    try:
        text, pages = readers[extension](data)
    except DocumentError:
        raise
    except Exception as error:  # Damaged files fail in many library-specific ways.
        raise DocumentError("unreadable") from error

    text = text.strip()
    _log_length(extension, data, text, pages)
    if not text:
        raise DocumentError("no_text")

    return Document(name, FILE_TYPES[extension], detect_language(text), pages, format_size(len(data)), text)


def _log_length(extension: str, data: bytes, text: str, pages: str) -> None:
    """TEMPORARY, for the v0.5 report about "too long": log how long a document is, and what the app does with it.

    Only numbers, never the name or the text of the document. It is a warning so that it shows in the terminal.
    """
    if not text:
        decision = "STOPPED no_text: no readable text was found"
    elif len(text) > LONG_DOCUMENT:
        decision = f"ASKS THE USER: {len(text)} characters is more than {LONG_DOCUMENT}"
    else:
        decision = "ACCEPTED"
    log.warning(
        "DOCUMENT LENGTH type=%s file_bytes=%d pages=%s characters=%d without_whitespace=%d without_repeated_lines=%d "
        "estimated_tokens=%d ask_above_characters=%d pypdf=%s decision=%s",
        extension, len(data), pages, len(text), len("".join(text.split())), sum(map(len, set(text.splitlines()))),
        len(text) // 4, LONG_DOCUMENT, pypdf_version, decision,
    )


def detect_language(text: str) -> str:
    try:
        return LANGUAGES.get(detect(text[:5000]), UNKNOWN)
    except LangDetectException:
        return UNKNOWN


def format_size(size: int) -> str:
    if size < 1024:
        return f"{size} bytes"
    if size < 1024 * 1024:
        return f"{size / 1024:.0f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def _read_pdf(data: bytes) -> tuple[str, str]:
    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):
        raise DocumentError("password")
    return "\n\n".join(page.extract_text() for page in reader.pages), str(len(reader.pages))


def _read_docx(data: bytes) -> tuple[str, str]:
    blocks = []
    for block in open_docx(BytesIO(data)).iter_inner_content():
        if isinstance(block, Table):
            blocks.extend(" | ".join(cell.text for cell in row.cells) for row in block.rows)
        else:
            blocks.append(block.text)
    return "\n".join(blocks), _docx_pages(data)


def _docx_pages(data: bytes) -> str:
    """Word stores its last page count in the file; other programs may not."""
    with zipfile.ZipFile(BytesIO(data)) as archive:
        if "docProps/app.xml" not in archive.namelist():
            return UNKNOWN
        match = re.search(rb"<Pages>(\d+)</Pages>", archive.read("docProps/app.xml"))
    return f"About {int(match[1])}" if match and int(match[1]) else UNKNOWN


def _read_txt(data: bytes) -> tuple[str, str]:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16"), UNKNOWN
    try:
        return data.decode("utf-8-sig"), UNKNOWN
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace"), UNKNOWN
