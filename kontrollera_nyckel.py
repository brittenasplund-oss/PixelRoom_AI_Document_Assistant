"""Visar vilken API-nyckel appen använder och vad Anthropic svarar. Ändrar ingenting och skriver aldrig ut nyckeln.

Lägg filen bredvid app.py och kör i samma terminal som appen:  python kontrollera_nyckel.py
"""

import hashlib
import os
import re
import sys
import tomllib
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
sys.path.insert(0, str(HERE))
OLD_KEY = "5807e6e57ab5"  # Kontrollsumma av nyckeln i den tidigare zip-filen. Nyckeln går inte att läsa ut ur den.


def describe(key) -> str:
    if not key:
        return "saknas"
    key = str(key)
    notes = ["DEN GAMLA NYCKELN" if hashlib.sha256(key.strip().encode()).hexdigest()[:12] == OLD_KEY else "inte den gamla nyckeln"]
    if not re.fullmatch(r"sk-ant-[A-Za-z0-9_-]{60,}", key):
        notes.append("OVÄNTAT FORMAT (avklippt eller extra tecken)")
    return f"slutar på ...{key[-4:] if len(key) > 20 else '?'}, {len(key)} tecken, {', '.join(notes)}"


print("Mapp:", HERE)
print("\n1. Var nyckeln finns")
print("   Miljövariabel:", describe(os.environ.get("ANTHROPIC_API_KEY")))
for path in (Path.home() / ".streamlit" / "secrets.toml", HERE / ".streamlit" / "secrets.toml"):
    if not path.exists():
        print(f"   {path}: FILEN FINNS INTE")
        continue
    changed = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    try:
        found = describe(tomllib.loads(path.read_text(encoding="utf-8")).get("ANTHROPIC_API_KEY"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        found = f"FILEN GÅR INTE ATT LÄSA ({type(error).__name__})"
    print(f"   {path} (ändrad {changed}): {found}")
for name in ("ANTHROPIC_BASE_URL", "ANTHROPIC_CUSTOM_HEADERS", "ANTHROPIC_MODEL"):
    if os.environ.get(name):
        print(f"   OBS: miljövariabeln {name} är satt och påverkar anropet")

import anthropic  # noqa: E402
import streamlit as st  # noqa: E402

from assistant import ai  # noqa: E402

try:
    st.secrets.load_if_toml_exists()  # Samma sak som "streamlit run" gör vid start.
    client = ai._create_client()  # Appens egen kod.
except Exception as error:
    sys.exit(f"\nRESULTAT: Appen hittar ingen nyckel ({type(error).__name__}).")

print("\n2. Nyckeln som appen skickar")
print("  ", describe(client.api_key))
print("   Till:", client.base_url.host, "| modell:", ai._model(), "| anthropic", anthropic.__version__)

print("\n3. Svar från Anthropic")
try:
    client.messages.create(model=ai._model(), max_tokens=16, messages=[{"role": "user", "content": "Hej"}])
    print("RESULTAT: Nyckeln fungerar.")
except anthropic.APIStatusError as error:
    body = error.body if isinstance(error.body, dict) else {}
    detail = body.get("error") if isinstance(body.get("error"), dict) else {}
    print(f"RESULTAT: HTTP {error.status_code} {type(error).__name__}")
    print("   Typ:", detail.get("type", "okänd, svaret kom kanske inte från Anthropic"))
    print("   Text:", detail.get("message", "-"))
    print("   Request-id:", error.request_id)
except anthropic.APIConnectionError as error:
    print(f"RESULTAT: Ingen kontakt med Anthropic ({type(error).__name__}).")
