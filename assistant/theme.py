"""PixelRoom Design System: colours, icons and styles for the whole app."""

from base64 import b64encode
from functools import lru_cache
from pathlib import Path

import streamlit as st

from assistant.documents import MAX_FILE_MB

ASSETS = Path(__file__).resolve().parent.parent / "Assets"

# Keep these colours in step with .streamlit/config.toml.
TOKENS = {
    "green": "#96D587",
    "green-hover": "#BDEAA9",
    "on-green": "#06210F",
    "background": "#0B211A",
    "surface": "#123026",
    "surface-hover": "#193F32",
    "line": "#2A5445",
    "line-strong": "#5F8B78",
    "text": "#F1F7F3",
    "muted": "#B9CEC4",
    "error": "#FFA8A8",
    "radius": "16px",
    "shadow": "0 12px 32px rgb(2 12 8 / 0.28)",
    "upload-hint": f'"PDF, Word or text file, up to {MAX_FILE_MB} MB"',
}

# Style key of each element that shows an icon, and its Lucide icon.
ICONS = {
    "action_summarize": "list-checks",
    "action_explain": "lightbulb",
    "action_translate": "languages",
    "action_ask_questions": "message-circle-question-mark",
    "copy": "copy",
    "save": "download",
    "share": "share-2",
    "new_analysis": "rotate-ccw",
    "upload": "upload",
}


def data_uri(content: bytes, mime: str) -> str:
    return f"data:{mime};base64,{b64encode(content).decode()}"


def icon_uri(name: str) -> str:
    return data_uri((ASSETS / "icons" / f"{name}.svg").read_bytes(), "image/svg+xml")


@lru_cache
def stylesheet() -> str:
    tokens = "".join(f"--pr-{name}:{value};" for name, value in TOKENS.items())
    icons = "".join(
        f'.st-key-{key}{{--pr-icon:url("{icon_uri(icon)}")}}' for key, icon in ICONS.items()
    )
    icons += f'.pr-file-icon{{--pr-icon:url("{icon_uri("file-text")}")}}'
    css = (Path(__file__).parent / "styles.css").read_text(encoding="utf-8")
    return f"<style>:root{{{tokens}}}{icons}{css}</style>"


def apply_theme() -> None:
    st.html(stylesheet())
