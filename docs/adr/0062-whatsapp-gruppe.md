# ADR 0062: Morgenübersicht in die WhatsApp-Gruppe

Status: angenommen · 14.12.2026 · ergänzt ADR 0045

## Kontext
Die Telegram-Nachricht kam nicht mehr an, und das Team nutzt WhatsApp: Johann hat eine
Gruppe angelegt. Die offizielle WhatsApp Cloud API darf nicht in Gruppen schreiben,
CallMeBot war im November voll.

## Entscheidung (Nele, 14.12.2026)
- Eigener Container `whatsapp` mit **WAHA** (Core, Engine NOWEB, ohne Browser, wenig
  Speicher), verknüpft wie WhatsApp Web mit einer **zweiten Nummer des Shops**
  (Prepaid-SIM), nicht mit einer privaten.
- Der Container startet nur mit `COMPOSE_PROFILES=whatsapp`, veröffentlicht keinen Port
  und verlangt `MB_WAHA_API_KEY`.
- Einrichten per Kommandozeile: `whatsapp-koppeln NUMMER` (Code zum Eintippen),
  `whatsapp-gruppe EINLADUNGSLINK` (tritt bei, zeigt die Gruppen-ID), `whatsapp-test`.
- `MB_DIGEST_WHATSAPP_GROUP=…@g.us` in `.env`; leer = aus. Telegram und CallMeBot
  bleiben als Wege erhalten.

## Abgewogen
- Cloud API je Person einzeln: offiziell, aber keine Gruppe, Meta-Konto, ca. 4 ct je
  Nachricht.
- CallMeBot erneut: kostenlos, aber ohne Zusage und im November voll.

## Folgen
Inoffiziell und gegen die Nutzungsbedingungen von WhatsApp: Die Shop-Nummer kann gesperrt
werden. Deshalb nur interne Zahlen, keine Kundendaten, und nie eine private Nummer.
Ist die Verknüpfung weg (Handy lange aus, Sperre), schreibt der Worker nur eine Warnung
ins Log; die Morgenmail geht trotzdem raus.
