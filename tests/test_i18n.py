import ast
import re
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from assistant import ai, documents, i18n

ROOT = Path(__file__).resolve().parent.parent
APP = (ROOT / "app.py").read_text(encoding="utf-8")
TEXTS = i18n.load_languages()
REFERENCE = TEXTS[i18n.FALLBACK_LANGUAGE]


def placeholders(text) -> set[str]:
    return set(re.findall(r"{(\w+)}", str(text)))


@pytest.mark.parametrize("code", TEXTS)
def test_every_language_has_the_same_texts_and_placeholders(code):
    assert TEXTS[code].keys() == REFERENCE.keys()
    assert [key for key in REFERENCE if placeholders(TEXTS[code][key]) != placeholders(REFERENCE[key])] == []


def test_every_text_in_the_code_exists():
    keys = re.findall(r'\bt\("([\w.]+)"', APP) + re.findall(r"TEXT\(([\w.]+)\)", APP)
    keys += [f"errors.ai.{code}" for code in re.findall(r'AIError\("(\w+)"\)', Path(ai.__file__).read_text("utf-8"))]
    source = Path(documents.__file__).read_text("utf-8")
    keys += [f"errors.document.{code}" for code in re.findall(r'DocumentError\("(\w+)"\)', source)]
    assert len(keys) > 50
    assert [key for key in keys if key not in REFERENCE] == []


def test_app_has_no_hardcoded_texts():
    """The first argument and the label of a Streamlit call is never a written text."""
    calls = {"button", "download_button", "file_uploader", "form_submit_button", "selectbox", "text_area", "text_input",
             "dialog", "spinner", "error", "warning", "info", "success", "toast", "expander", "markdown", "write",
             "show_heading", "title", "header", "subheader", "caption", "radio", "checkbox", "toggle", "tabs"}
    found = []
    for node in ast.walk(ast.parse(APP)):
        if isinstance(node, ast.Call):
            name = getattr(node.func, "attr", getattr(node.func, "id", ""))
            values = node.args[:1] + [k.value for k in node.keywords if k.arg in ("label", "placeholder", "help", "title")]
            if name in calls and any(isinstance(value, (ast.Constant, ast.JoinedStr)) for value in values):
                found.append(f"line {node.lineno}: {name}")
    assert found == []
    assert re.findall("[åäöÅÄÖ]", APP) == []


@pytest.fixture
def session(monkeypatch):
    """Set the language of the session, without a running app."""
    state = type("State", (dict,), {"__getattr__": dict.__getitem__, "__setattr__": dict.__setitem__})()
    monkeypatch.setattr(st, "session_state", state)
    return state


@pytest.mark.parametrize(
    ("cookie", "locale", "language"),
    [("en", "sv-SE", "en"), (None, "en-GB", "en"), (None, "sv-SE", "sv"), (None, "ja-JP", "sv"), ("xx", None, "sv")],
)
def test_first_language(session, monkeypatch, cookie, locale, language):
    context = type("Context", (), {"cookies": {i18n.COOKIE: cookie} if cookie else {}, "locale": locale})
    monkeypatch.setattr(st, "context", context)
    assert i18n.current_language() == language


@pytest.mark.parametrize(
    ("name", "swedish", "english"),
    [
        ("German", "tyska", "German"),
        ("zh", "kinesiska", "Chinese"),
        ("Chinese (Simplified)", "kinesiska (förenklad)", "Chinese (Simplified)"),
        ("Simplified Chinese", "kinesiska (förenklad)", "Chinese (Simplified)"),
        ("Portuguese (Brazil)", "portugisiska (Brasilien)", "Portuguese (Brazil)"),
        ("Klingon", "Klingon", "Klingon"),
    ],
)
def test_language_names(session, name, swedish, english):
    session["language"] = "sv"
    assert i18n.language_name(name, in_sentence=True) == swedish
    session["language"] = "en"
    assert i18n.language_name(name, in_sentence=True) == english


def test_a_new_language_only_needs_a_file(session, monkeypatch, tmp_path):
    for path in i18n.LANGUAGE_FILES.glob("*.json"):
        (tmp_path / path.name).write_bytes(path.read_bytes())
    (tmp_path / "de.json").write_text('{"meta": {"name": "Deutsch"}, "result": {"save": "Sichern"}}', encoding="utf-8")
    monkeypatch.setattr(i18n, "LANGUAGE_FILES", tmp_path)
    i18n.load_languages.cache_clear()
    try:
        session["language"] = "de"
        assert i18n.t("result.save") == "Sichern"
        assert i18n.t("result.share") == "Share"  # A missing text is shown in English.
    finally:
        i18n.load_languages.cache_clear()


def test_the_selector_changes_the_app():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not app.exception
    app.selectbox(key="language_selector").set_value("en").run()
    assert not app.exception
    assert app.session_state["language"] == "en"
    assert app.expander[0].proto.label == REFERENCE["privacy.title"]
