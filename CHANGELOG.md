# Ändringslogg

## v0.4 Beta Preview – 2026-12-29

### Ändrat
- **Ny analys** rensar sessionen, tar bort dokumentet och går till steg 1. Tidigare behölls dokumentet.
- Sidhuvudet visar den nya gröna P-logotypen från `Assets/logo.svg`. Tidigare var logotypen inritad i `app.py`.
- Appikonerna och Streamlits accentfärg har samma salviagröna färg som knapparna.
- Resultatkortet för en översättning heter "Översatt dokument".

### Tillagt
- En diskret Beta-banner längst ner på startsidan.
- Knappen **💬 Skicka feedback** i bannern öppnar ett förifyllt mejl till feedback@pixelroomdesign.com,
  med fält för version, språk, problem, steg, förväntat och faktiskt resultat.
- Ikoner och `manifest.json` i `static/`. De saknades i projektet.
- **Tillbaka** finns även på sidan som visas när AI-analysen misslyckas.

### Rättat
- Resultatkortet upprepar inte titeln, till exempel "Översättning" på det nya språket eller "Sammanfattning".
- Den kopierade, sparade och delade texten upprepar inte heller rubriken.
- Ett för långt dokument får ett eget felmeddelande.
- Testerna följer appens svenska texter.
- Texten om antal alternativ för skärmläsare är på svenska.
- Landsnamn i språk behåller stor bokstav, till exempel "portugisiska (Brasilien)".
- Avståndet mellan ikon och text är lika i alla knappar.
- Resultatrubriken ryms på skärmar som är 320 px breda.
