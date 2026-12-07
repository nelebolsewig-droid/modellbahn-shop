# ADR 0056: Eigene Übersetzung ohne fremden Dienst

Status: angenommen · 07.12.2026

## Kontext
Kunden aus Tschechien, Frankreich, den Niederlanden, der Ukraine, Russland und dem
englischsprachigen Raum sollen den Shop in ihrer Sprache lesen. Ein Übersetzungsdienst
(Google, DeepL) im Browser oder auf dem Server schickt Seiteninhalte an Dritte; das will
die Werkstatt nicht. Kleine Offline-Modelle auf dem Werkstatt-Mac waren für Tschechisch,
Ukrainisch und Russisch unbrauchbar (Test vom 06.12.2026).

## Entscheidung
- Sprachen: de (Original), en, fr, nl, cs, uk, ru. Die Wahl steht im Cookie `mb_lang`
  (ein Jahr, nur technisch nötig, in der Datenschutzerklärung genannt); ohne Cookie
  ist der Shop deutsch. Das Stellwerk bleibt deutsch.
- Feste Shop-Texte: Der deutsche Text im Code ist zugleich der Schlüssel
  (`t("…")`, in Konstanten `m("…")`). Die Wörterbücher liegen in
  `frontend/src/lib/i18n/messages/<sprache>.json` und werden mit dem Code übersetzt;
  ein Test schlägt fehl, wenn ein Text oder ein Platzhalter fehlt. Sätze mit Links oder
  Hervorhebungen sind ganze Sätze mit `{platzhalter}` (`rich()`), damit jede Sprache
  ihre Wortstellung behält. Datum und Ländernamen formatiert der Browser (Intl).
- Inhalte aus dem Stellwerk (Produkte, Kategorien, Hilfestellung): Übersetzungsspeicher
  `i18n.translations` (Migration 0047). Schlüssel ist ein Hash des deutschen Textes; eine
  Übersetzung gilt nur, solange der deutsche Text unverändert ist. Die Shop-API liefert
  mit `?lang=` die Übersetzung, sonst den deutschen Text.
- Neue oder geänderte Texte übersetzt ein wöchentlicher Lauf (Claude) über
  `/api/v1/webhooks/translations` (`/missing`, `PUT`), geschützt mit
  `MB_TRANSLATION_TOKEN`.
- AGB, Widerrufsbelehrung, Datenschutz und Impressum bleiben deutsch; in anderen
  Sprachen steht darüber, dass nur die deutsche Fassung verbindlich ist.

## Folgen
- Neue feste Texte brauchen beim Programmieren die sechs Übersetzungen (Test).
- Neue Produkte erscheinen bis zum nächsten Lauf deutsch.
- Seiten lesen das Cookie und werden deshalb pro Anfrage gerendert.
