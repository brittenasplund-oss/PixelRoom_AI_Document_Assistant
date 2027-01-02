"""The language of the app: every text on the screen, the user's choice, and the selector.

Each file in languages/ is one language, and the file name is its code. A new file is a new language, without changes
in the code. See "Languages" in README.md.
"""

import json
import logging
import re
from functools import lru_cache
from pathlib import Path

import streamlit as st

LANGUAGE_FILES = Path(__file__).resolve().parent.parent / "languages"
DEFAULT_LANGUAGE = "sv"  # When neither an earlier choice nor the browser's language can be used.
FALLBACK_LANGUAGE = "en"  # For a text that is missing in another language.
COOKIE = "pixelroom_language"
COOKIE_SECONDS = 365 * 24 * 60 * 60

# The names in st.session_state. They are about the user, not the document, so "New analysis" keeps them.
STATE_NAMES = ("language", "language_chosen")

log = logging.getLogger(__name__)


def _flatten(texts: dict, prefix: str = "") -> dict:
    """{"result": {"save": "Spara"}} becomes {"result.save": "Spara"}. A list is a text with several lines."""
    flat = {}
    for name, value in texts.items():
        if isinstance(value, dict):
            flat |= _flatten(value, f"{prefix}{name}.")
        else:
            flat[prefix + name] = "\n".join(value) if isinstance(value, list) else value
    return flat


@lru_cache
def load_languages() -> dict[str, dict]:
    """The texts of every language, by language code. The files are read once, when the app starts."""
    return {
        path.stem.lower(): _flatten(json.loads(path.read_text(encoding="utf-8")))
        for path in sorted(LANGUAGE_FILES.glob("*.json"))
    }


def _supported(code: str | None) -> str | None:
    """Find the language for a code from the browser, such as "en-GB"."""
    code = (code or "").lower()
    return next((option for option in (code, code.partition("-")[0]) if option in load_languages()), None)


def current_language() -> str:
    """The choice in this session, then the saved choice, then the browser's language, then the default."""
    if "language" not in st.session_state:
        st.session_state.language = (
            _supported(st.context.cookies.get(COOKIE)) or _supported(st.context.locale) or DEFAULT_LANGUAGE
        )
    return st.session_state.language


def t(key: str, **values) -> str:
    """Give a text in the language of the app, with {name} replaced by the value of name."""
    languages = load_languages()
    text = languages[current_language()].get(key)
    if text is None:
        log.warning("The text %s is missing in %s.json", key, current_language())
        text = languages[FALLBACK_LANGUAGE].get(key, key)
    for name, value in values.items():
        text = text.replace(f"{{{name}}}", str(value))
    return text


def text_group(prefix: str) -> dict[str, str]:
    """Every text below a name, such as all of "streamlit.labels"."""
    start = f"{prefix}."
    return {key.removeprefix(start): t(key) for key in load_languages()[FALLBACK_LANGUAGE] if key.startswith(start)}


def ai_language() -> str:
    """The English name of the language, for the instructions to the AI."""
    return t("meta.english_name")


def section_title(name: str, language: str) -> str | None:
    """The title of a part of a response. The response has its own language, which is given by its English name."""
    for texts in load_languages().values():
        if texts["meta.english_name"] == language:
            return texts.get(f"sections.{name}")
    return None


def language_name(name: str, in_sentence: bool = False) -> str:
    """Translate a language code or the English name of a language, or give the name itself."""
    base, _, detail = name.strip().partition("(")
    words = re.split(r"[\s\-_]+", base.strip().lower())
    english_names, details = load_languages()[FALLBACK_LANGUAGE], text_group("language_details")
    if words[0] in details and len(words) == 2:  # "Simplified Chinese"
        words.reverse()
    for code, translated in text_group("language_names").items():
        if words[0] in (code, english_names[f"language_names.{code}"].lower()):
            if in_sentence and load_languages()[current_language()].get("meta.lowercase_language_names"):
                translated = translated[:1].lower() + translated[1:]
            variant = " ".join(words[1:] if len(words[0]) > 3 else []) or detail.rstrip(") ").lower()
            return f"{translated} ({details[variant]})" if variant in details else translated
    return name


def _choose_language() -> None:
    st.session_state.language = st.session_state.language_selector
    st.session_state.language_chosen = True


def _save_choice() -> None:
    """Remember the choice in a cookie. Streamlit can read cookies, but only the browser can write them."""
    st.html(
        f'<script>document.cookie = "{COOKIE}={current_language()}; max-age={COOKIE_SECONDS}; path=/; SameSite=Lax"'
        ' + (location.protocol === "https:" ? "; Secure" : "");</script>',
        unsafe_allow_javascript=True,
    )


def show_language_selector() -> None:
    names = {code: texts["meta.name"] for code, texts in load_languages().items()}
    st.session_state.language_selector = current_language()
    with st.container(key="language"):
        st.selectbox(
            t("app.language"), sorted(names, key=lambda code: names[code].casefold()), key="language_selector",
            format_func=lambda code: f"🌐 {names[code]}", on_change=_choose_language, filter_mode=None,
            placeholder=t("app.language"), label_visibility="collapsed",
        )
        if st.session_state.get("language_chosen"):
            _save_choice()
