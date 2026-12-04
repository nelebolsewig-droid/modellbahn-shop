# ADR 0054: Hilfestellung, Projektfotos und Bilder der Partner

Status: angenommen · 03.12.2026

## Kontext
Die Werkstatt will Kunden beim Zusammenbau helfen (Themen mit Fotos und Text), zu Projekten
Fotos zeigen und die Produkte der Partner-Labels (Vehicle World 3D, MilMod) mit deren Logo
statt mit adp zeigen. Die Bilder von Decals und Partnerprodukten bringen eigene Schrift mit;
unsere Schilder (Wortmarke, „Bausatz“) darauf sahen unruhig aus.

## Entscheidung
- Neue Tabelle `site.help_topics` (Migration 0044): Thema, Kurztext, Text (Leerzeile =
  Absatz), Fotos, veröffentlicht. Der Shop zeigt veröffentlichte Themen unter
  `/hilfestellung` als Kacheln, die ältesten zuerst; jedes Thema hat eine eigene Seite
  `/hilfestellung/{id}` mit den Fotos untereinander. Gepflegt im Stellwerk unter
  „Hilfestellung“ (Inhaber und Mitarbeiter).
- Fotos von Projekten und Hilfestellungen sind eine geordnete Liste von Bild-IDs
  (`photo_ids uuid[]`, höchstens 12, ohne Fremdschlüssel). Hochgeladen wird wie beim
  Messefoto ohne Fotostudio; der Shop zeigt nur fertig verarbeitete Bilder.
- Die Produktseite bekommt `label`. Bei Partner-Labels und Decals zeigt die Bühne die
  Fotos ohne unsere Schilder und mit wenig Rand. Das Partnerlogo steht neben der
  Artikelnummer und auf den Katalogkarten statt der adp-Wortmarke.
- Die Logos liegen als `frontend/public/partner/<label>.svg`. Bis die echten Logos da sind,
  sind es Platzhalter; zum Tausch genügt es, die Datei zu ersetzen (Seitenverhältnis in
  `partner-logo.tsx` anpassen).
