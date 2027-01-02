"""Reusable interface parts."""

from html import escape

import streamlit as st

from assistant.ai import APP_LANGUAGE, Response
from assistant.documents import Document
from assistant.theme import ASSETS, data_uri

SECTIONS = ("summary", "key_points", "important_notes", "recommendations", "next_steps")

# The titles of SECTIONS, and last the title of a translation. One row for each language in TARGET_LANGUAGES.
SECTION_TITLES = {
    "Arabic": (
        "الملخص", "النقاط الرئيسية", "ملاحظات مهمة", "التوصيات", "الخطوات التالية", "الترجمة",
    ),
    "Chinese (Simplified)": (
        "摘要", "要点", "重要提示", "建议", "后续步骤", "译文",
    ),
    "Danish": (
        "Resumé", "Vigtige punkter", "Vigtigt at huske", "Anbefalinger", "Næste skridt", "Oversættelse",
    ),
    "Dutch": (
        "Samenvatting", "Belangrijkste punten", "Belangrijke opmerkingen", "Aanbevelingen", "Volgende stappen", "Vertaling",
    ),
    "English": (
        "Summary", "Key Points", "Important Notes", "Recommendations", "Next Steps", "Translation",
    ),
    "Finnish": (
        "Yhteenveto", "Tärkeimmät kohdat", "Tärkeää huomioida", "Suositukset", "Seuraavat vaiheet", "Käännös",
    ),
    "French": (
        "Résumé", "Points clés", "Remarques importantes", "Recommandations", "Prochaines étapes", "Traduction",
    ),
    "German": (
        "Zusammenfassung", "Wichtige Punkte", "Wichtige Hinweise", "Empfehlungen", "Nächste Schritte", "Übersetzung",
    ),
    "Greek": (
        "Περίληψη", "Βασικά σημεία", "Σημαντικές σημειώσεις", "Συστάσεις", "Επόμενα βήματα", "Μετάφραση",
    ),
    "Hindi": (
        "सारांश", "मुख्य बिंदु", "महत्वपूर्ण बातें", "सुझाव", "अगले कदम", "अनुवाद",
    ),
    "Italian": (
        "Riepilogo", "Punti chiave", "Note importanti", "Raccomandazioni", "Prossimi passi", "Traduzione",
    ),
    "Japanese": (
        "要約", "重要なポイント", "注意事項", "推奨事項", "次のステップ", "翻訳",
    ),
    "Korean": (
        "요약", "핵심 사항", "중요 참고 사항", "권장 사항", "다음 단계", "번역",
    ),
    "Norwegian": (
        "Sammendrag", "Viktige punkter", "Viktig å huske", "Anbefalinger", "Neste steg", "Oversettelse",
    ),
    "Persian": (
        "خلاصه", "نکات کلیدی", "نکات مهم", "توصیه‌ها", "گام‌های بعدی", "ترجمه",
    ),
    "Polish": (
        "Podsumowanie", "Najważniejsze punkty", "Ważne uwagi", "Zalecenia", "Następne kroki", "Tłumaczenie",
    ),
    "Portuguese": (
        "Resumo", "Pontos principais", "Observações importantes", "Recomendações", "Próximos passos", "Tradução",
    ),
    "Russian": (
        "Краткое содержание", "Ключевые моменты", "Важные замечания", "Рекомендации", "Следующие шаги", "Перевод",
    ),
    "Somali": (
        "Soo koobid", "Qodobbada muhiimka ah", "Xusuusin muhiim ah", "Talooyin", "Tallaabooyinka xiga", "Turjumaad",
    ),
    "Spanish": (
        "Resumen", "Puntos clave", "Notas importantes", "Recomendaciones", "Próximos pasos", "Traducción",
    ),
    "Swedish": (
        "Sammanfattning", "Viktiga punkter", "Viktigt att tänka på", "Rekommendationer", "Nästa steg", "Översättning",
    ),
    "Turkish": (
        "Özet", "Önemli noktalar", "Önemli notlar", "Öneriler", "Sonraki adımlar", "Çeviri",
    ),
    "Ukrainian": (
        "Короткий зміст", "Ключові моменти", "Важливі зауваження", "Рекомендації", "Наступні кроки", "Переклад",
    ),
}

# The titles of the sections that only Explain and Ask Questions have. Those responses are always in APP_LANGUAGE.
ACTION_TITLES = {
    "explanation": "Förklaring", "concepts": "Begrepp", "reason": "Orsak", "examples": "Exempel",
    "answer": "Svar", "motivation": "Motivering",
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


def section_titles(response: Response) -> dict[str, str]:
    """The titles in the same language as the text of the response."""
    titles = SECTION_TITLES.get(response.language, SECTION_TITLES[APP_LANGUAGE])
    return dict(zip((*SECTIONS, "translation"), titles, strict=True)) | ACTION_TITLES


def response_sections(response: Response) -> list[tuple[str, str, str | list[str]]]:
    """List name, title and content in display order, shared by the screen and the text version.

    The response decides which sections there are, so each action has its own layout. Empty sections are left out.
    """
    titles = section_titles(response)
    sections = {"translation": response.translation, **(dict(response.sections) if response.sections else {})}
    return [(name, titles[name], content) for name, content in sections.items() if content]


def response_card(response: Response) -> None:
    parts = []
    for name, title, content in response_sections(response):
        if isinstance(content, str):
            body = f'<p dir="auto">{escape(content)}</p>'
        else:
            tag = "ol" if name == "next_steps" else "ul"
            items = "".join(f'<li dir="auto">{escape(item)}</li>' for item in content)
            body = f'<{tag} dir="auto">{items}</{tag}>'
        parts.append(f'<section><h2 dir="auto">{escape(title)}</h2>{body}</section>')
    st.html(f'<div class="pr-card pr-response">{"".join(parts)}</div>')


def response_text(title: str, response: Response) -> str:
    """The response as plain text, for Copy, Save and Share."""
    parts = [title]
    for name, heading_text, content in response_sections(response):
        if isinstance(content, str):
            body = content
        elif name == "next_steps":
            body = "\n".join(f"{number}. {item}" for number, item in enumerate(content, 1))
        else:
            body = "\n".join(f"- {item}" for item in content)
        # "Översättning: Avtal.pdf" already says what the first section is.
        repeated = len(parts) == 1 and title.startswith(f"{heading_text}:")
        parts.append(body if repeated else f"{heading_text}\n{body}")
    return "\n\n".join(parts) + "\n"


def browser_button(label: str, title: str, text: str) -> None:
    """A Copy or Share button that runs in the browser without a rerun."""
    mode = label.lower()
    with st.container(key=mode):
        _browser_button(data={"mode": mode, "label": label, "title": title, "text": text}, key=f"{mode}_button")
