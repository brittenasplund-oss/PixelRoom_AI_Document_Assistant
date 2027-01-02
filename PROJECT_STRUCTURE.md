# PixelRoom AI Document Assistant

## Aktiv utvecklingsmapp

PixelRoom_AI_Document_Assistant_04

---

## Projektstruktur

```
Assets/             Bilder, ikoner och grafik
assistant/          Applikationens Python-moduler
Design/             UI-design och designresurser
Documentation/      All projektdokumentation
languages/          Appens texter, en fil per språk
static/             CSS, bilder och statiska filer
tests/              Tester
Versions/           Versionshantering

app.py              Huvudprogram
README.md           Projektbeskrivning
CHANGELOG.md        Ändringar per version
PROJECT_STRUCTURE.md Projektstruktur
requirements.txt    Python-paket
requirements-dev.txt Python-paket för tester
.streamlit/         Inställningar för Streamlit och API-nyckel (secrets.toml)
.gitignore          Filer som inte ska versionshanteras
```

---

## Versionshantering

Aktiv utveckling sker alltid i:

PixelRoom_AI_Document_Assistant_XX

Stabila versioner sparas i:

Versions/
    v0.3
    v0.4
    v0.5
    v1.0_RC1
    v1.0

Gamla backup-filer sparas i:

Versions/Archive

---

## Regel

Det finns alltid endast **en aktiv app.py**.