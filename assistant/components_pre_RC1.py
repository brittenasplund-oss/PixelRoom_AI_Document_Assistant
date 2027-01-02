"""Reusable interface parts."""

from html import escape

import streamlit as st

from assistant.ai import Response
from assistant.documents import Document
from assistant.theme import ASSETS, data_uri

SECTION_TITLES = {
    "summary": "Summary",
    "key_points": "Key Points",
    "important_notes": "Important Notes",
    "recommendations": "Recommendations",
    "next_steps": "Next Steps",
}

# Copy and Share need the browser's clipboard and share sheet, which Streamlit buttons cannot reach.
_BROWSER_BUTTON_JS = """
async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const field = document.createElement("textarea");
    field.value = text;
    field.style.position = "fixed";
    field.style.opacity = "0";
    document.body.appendChild(field);
    field.select();
    const copied = document.execCommand("copy");
    field.remove();
    if (!copied) throw new Error("copy failed");
  }
}

export default function ({ data, parentElement }) {
  const button = parentElement.querySelector("button");
  const label = button.querySelector("span");
  let timer;
  label.textContent = data.label;

  const confirm = (message) => {
    clearTimeout(timer);
    label.textContent = message;
    timer = setTimeout(() => { label.textContent = data.label; }, 3000);
  };

  button.onclick = async () => {
    try {
      if (data.mode === "share" && navigator.share) {
        await navigator.share({ title: data.title, text: data.text });
        return;
      }
      await copyText(data.text);
      confirm(data.mode === "share" ? "Copied to share" : "Copied");
    } catch (error) {
      if (error.name !== "AbortError") confirm("Try again");
    }
  };
  return () => clearTimeout(timer);
}
"""

_browser_button = st.components.v2.component(
    "pixelroom_browser_button",
    html='<button type="button" class="pr-button"><span aria-live="polite"></span></button>',
    js=_BROWSER_BUTTON_JS,
    isolate_styles=False,
)


def brand() -> None:
    """Show the logo file from Assets, or the name as text until there is one."""
    for filename, mime in (("logo.svg", "image/svg+xml"), ("logo.png", "image/png")):
        path = ASSETS / filename
        if path.exists():
            content = f'<img src="{data_uri(path.read_bytes(), mime)}" alt="PixelRoom">'
            break
    else:
        content = "<span>PixelRoom</span>"
    st.html(f'<div class="pr-brand">{content}</div>')


def heading(title: str, text: str) -> None:
    st.html(f'<div class="pr-heading"><h1>{escape(title)}</h1><p>{escape(text)}</p></div>')


def document_card(document: Document) -> None:
    details = {
        "File type": document.file_type,
        "Language": document.language,
        "Pages": document.pages,
        "File size": document.size,
    }
    rows = "".join(f"<div><dt>{label}</dt><dd>{escape(value)}</dd></div>" for label, value in details.items())
    st.html(
        f'<div class="pr-card"><div class="pr-document-head"><span class="pr-file-icon"></span>'
        f'<h2>{escape(document.name)}</h2></div><dl class="pr-details">{rows}</dl></div>'
    )


def action_card(title: str, description: str) -> bool:
    key = f"action_{title.lower().replace(' ', '_')}"
    return st.button(f"**{title}** {description}", key=key, width="stretch")


def response_sections(response: Response) -> list[tuple[str, str | list[str]]]:
    """List the sections in display order, shared by the screen and the text version."""
    sections = [(title, getattr(response.sections, field)) for field, title in SECTION_TITLES.items()]
    return [("Translation", response.translation), *sections] if response.translation else sections


def response_card(response: Response) -> None:
    parts = []
    for title, content in response_sections(response):
        if isinstance(content, str):
            body = f'<p dir="auto">{escape(content)}</p>'
        else:
            tag = "ol" if title == "Next Steps" else "ul"
            items = "".join(f'<li dir="auto">{escape(item)}</li>' for item in content)
            body = f'<{tag} dir="auto">{items}</{tag}>'
        parts.append(f"<section><h2>{title}</h2>{body}</section>")
    st.html(f'<div class="pr-card pr-response">{"".join(parts)}</div>')


def response_text(title: str, response: Response) -> str:
    """The response as plain text, for Copy, Save and Share."""
    parts = [title]
    for heading_text, content in response_sections(response):
        if isinstance(content, str):
            body = content
        elif heading_text == "Next Steps":
            body = "\n".join(f"{number}. {item}" for number, item in enumerate(content, 1))
        else:
            body = "\n".join(f"- {item}" for item in content)
        parts.append(f"{heading_text}\n{body}")
    return "\n\n".join(parts) + "\n"


def browser_button(label: str, title: str, text: str) -> None:
    """A Copy or Share button that runs in the browser without a rerun."""
    mode = label.lower()
    with st.container(key=mode):
        _browser_button(data={"mode": mode, "label": label, "title": title, "text": text}, key=f"{mode}_button")
