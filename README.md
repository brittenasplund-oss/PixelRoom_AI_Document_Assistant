# PixelRoom AI Document Assistant v0.5 Beta Preview

## New in v0.5

- 🌐 **The whole app in Swedish and English**, including error messages, dialogs and the feedback email
- 🎨 **A language selector** at the top right of the start page
- 💾 **The choice is remembered** between visits in the same browser
- 🤖 **AI responses in the chosen language**. A translation is still written in the language you translate into
- 🌍 **Ready for more languages**: a new language only needs a new file, see [Languages](#languages)

All changes are in [CHANGELOG.md](CHANGELOG.md) (in Swedish).

## Getting started

Requires Python 3.11 or later.

```bash
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # then add your API key
streamlit run app.py
```

Run the tests with `pip install -r requirements-dev.txt` and `python -m pytest`.

| Path | Contents |
| --- | --- |
| `app.py` | The four screens, their design and icons, and the flow between them. The active working file. |
| `languages/` | Every text in the app, one file for each language |
| `assistant/i18n.py` | The language of the app: texts, the user's choice and the selector |
| `assistant/documents.py` | Reads PDF, Word and text files |
| `assistant/ai.py` | Prompts, response structure and the AI provider |
| `assistant/components.py` | Response card, section titles and the text for Copy, Save and Share |
| `assistant/theme.py`, `assistant/styles.css` | Design System colours, icons and styles from v0.3. `app.py` has its own design. |
| `.streamlit/config.toml` | Streamlit theme and upload limit |
| `static/` | The browser and home screen icons, and `manifest.json` |
| `static/fonts/` | Inter. Streamlit only serves fonts from `static/`. |

The version is `APP_VERSION` in `app.py`. The Beta banner at the bottom of the start page is `show_beta_banner()` in `app.py`.
Its feedback button opens an email. The address, subject and version are the constants at the top of `app.py`, and the text is `beta.email` in `languages/`.
The logo at the top of every screen is `Assets/logo.svg`. Replace that file to change it.
The browser and home screen icons in `static/` are made from `Assets/app-icon.svg`.
Documents are sent to the configured AI provider for analysis. The app itself does not store them.
"New analysis" removes the document from the session. "Back" keeps it for another action.

## Languages

The user chooses the language at the top right of the start page. The choice is saved in the cookie `pixelroom_language`
for a year. Until then the app follows the browser's language, or uses Swedish when that language is not supported.

No text is written in the code. `t("result.save")` gives the text `save` in the group `result` of the current language.
In the CSS in `app.py`, write `TEXT(upload.choose)`.

To add a text, add it to every file in `languages/`. To add a language:

1. Copy `languages/en.json` to the code of the new language, for example `languages/de.json`.
2. Under `meta`, write the language's own name ("Deutsch"), its English name ("German"), and whether names of languages
   have a small first letter in a sentence.
3. Translate the texts to the right of each colon. Keep the names to the left, and the words in braces, such as `{count}`.
   Under `streamlit.labels`, the names to the left are Streamlit's own English texts.
4. Run `python -m pytest`, which finds missing texts, and restart the app. The language is then in the selector.
