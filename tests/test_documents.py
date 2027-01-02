from io import BytesIO

import pytest
from docx import Document as new_docx
from pypdf import PdfWriter

from assistant.documents import MAX_CHARACTERS, UNKNOWN, DocumentError, format_size, load_document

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
        ("a.jpg", b"x", "not supported"),
        ("a.txt", b"", "empty"),
        ("a.txt", b"  \n", "No text"),
        ("a.docx", b"not a zip", "could not be opened"),
        ("a.pdf", pdf_bytes(), "No text"),
        ("a.pdf", pdf_bytes("secret"), "password"),
        ("a.txt", b"a" * (MAX_CHARACTERS + 1), "too long"),
    ],
)
def test_unusable_files_get_a_clear_message(name, data, message):
    with pytest.raises(DocumentError, match=message):
        load_document(name, data)


def test_format_size():
    assert [format_size(size) for size in (12, 2048, 3 * 1024 * 1024)] == ["12 bytes", "2 KB", "3.0 MB"]
