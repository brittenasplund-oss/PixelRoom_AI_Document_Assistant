from io import BytesIO

import pytest
from docx import Document as new_docx
from pypdf import PdfWriter

from assistant.documents import LONG_DOCUMENT, UNKNOWN, DocumentError, format_size, load_document

SWEDISH = "Hyresavtalet gäller tills vidare och hyran betalas i förskott varje månad. " * 3


def pdf_bytes(password=None):
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    if password:
        writer.encrypt(password)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_text_file():
    document = load_document("Avtal.TXT", SWEDISH.encode())
    assert (document.file_type, document.language, document.pages) == ("Text file", "Swedish", UNKNOWN)


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16", "cp1252"])
def test_text_encodings(encoding):
    assert "gäller" in load_document("a.txt", SWEDISH.encode(encoding)).text


def test_word_file_keeps_tables():
    source, buffer = new_docx(), BytesIO()
    source.add_paragraph(SWEDISH)
    table = source.add_table(1, 2)
    table.cell(0, 0).text, table.cell(0, 1).text = "Hyra", "8 450 kr"
    source.save(buffer)
    assert "Hyra | 8 450 kr" in load_document("a.docx", buffer.getvalue()).text


@pytest.mark.parametrize(
    ("name", "data", "message"),
    [
        ("a.jpg", b"x", "unsupported"),
        ("a.txt", b"", "empty"),
        ("a.txt", b"  \n", "no_text"),
        ("a.docx", b"not a zip", "unreadable"),
        ("a.pdf", pdf_bytes(), "no_text"),
        ("a.pdf", pdf_bytes("secret"), "password"),
    ],
)
def test_unusable_files_give_the_name_of_a_message(name, data, message):
    with pytest.raises(DocumentError, match=message):
        load_document(name, data)


def test_format_size():
    assert [format_size(size) for size in (12, 2048, 3 * 1024 * 1024)] == ["12 bytes", "2 KB", "3.0 MB"]


@pytest.mark.parametrize(("length", "decision"), [(LONG_DOCUMENT, "ACCEPTED"), (LONG_DOCUMENT + 1, "ASKS")])
def test_the_length_is_logged_without_the_text(caplog, length, decision):
    data = ("hemligt " * length)[:length - 1].encode() + b"x"
    assert load_document("Avtal.txt", data).is_long == (length > LONG_DOCUMENT)
    assert f"characters={length} " in caplog.text and f"decision={decision}" in caplog.text
    assert "hemligt" not in caplog.text and "Avtal" not in caplog.text
