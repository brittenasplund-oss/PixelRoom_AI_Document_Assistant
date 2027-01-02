# PixelRoom AI Document Assistant v0.4 Beta Preview

Requires Python 3.11 or later.

```bash
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # then add your API key
streamlit run app.py
```

Run the tests with `pip install -r requirements-dev.txt` and `python -m pytest`.

| Path | Contents |
| --- | --- |
| `app.py` | The four screens, their design, icons and Swedish texts, and the flow between them. The active working file. |
| `assistant/documents.py` | Reads PDF, Word and text files |
| `assistant/ai.py` | Prompts, response structure and the AI provider |
| `assistant/components.py` | Response card, section titles and the text for Copy, Save and Share |
| `assistant/theme.py`, `assistant/styles.css` | Design System colours, icons and styles from v0.3. `app.py` has its own design. |
| `.streamlit/config.toml` | Streamlit theme and upload limit |
| `static/` | The browser and home screen icons, and `manifest.json` |
| `static/fonts/` | Inter. Streamlit only serves fonts from `static/`. |

The version is `APP_VERSION` in `app.py`. The Beta banner at the bottom of the start page is `show_beta_banner()` in `app.py`.
Its feedback button opens an email. The address, subject, text and version are the constants at the top of `app.py`.
The logo at the top of every screen is `Assets/logo.svg`. Replace that file to change it.
The browser and home screen icons in `static/` are made from `Assets/app-icon.svg`.
Documents are sent to the configured AI provider for analysis. The app itself does not store them.
"Ny analys" removes the document from the session. "Tillbaka" keeps it for another action.
