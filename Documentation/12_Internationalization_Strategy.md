Internationalization (i18n) Strategy
Version: 1.0
Status: Approved
Date: 2026-12-27

Internationalization (i18n) Strategy
Purpose
AI Document Assistant shall be designed as a multilingual application from the beginning.

The goal is that the entire user interface can be translated without modifying the application logic.
Architecture
All visible text must be separated from the application code.

No user interface text shall be hardcoded inside app.py.

Language resources will be stored in dedicated language files.

Example:
languages/
    sv.json
    en.json
    de.json
    fr.json
    es.json

Language Selection
The user selects the application language the first time the app starts.

The selected language is stored and reused automatically.

Users can change language later in Settings.
Scope
The selected language controls:
- Menus
- Buttons
- Headings
- Help texts
- Error messages
- Status messages
- AI prompts (where appropriate)
Initial Languages
Version 1.0
- Swedish
- English
Additional languages will be added without changing the application architecture.
Long-term Goal
The application shall be globally deployable.

Adding a new language should only require creating a new language file.

Future Vision

AI Document Assistant is designed as a global product.

The architecture shall support unlimited languages without requiring changes to the application logic.

Internationalization is considered a core architectural principle of the platform.