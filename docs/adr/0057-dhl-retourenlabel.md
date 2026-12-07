# ADR 0057: Retourenlabels mit DHL Retoure

Status: angenommen · 07.12.2026

## Kontext
Kunden schicken Pakete zurück (Widerruf, Umtausch, Reklamation). Bisher konnte das
Stellwerk nur Versandlabels buchen (ADR 0023); für Rücksendungen musste die Werkstatt eine
Paketmarke privat kaufen. DHL bietet für Geschäftskunden „DHL Retoure“ mit der Parcel DE
Returns API (v1) an: Retourenlabel als PDF und QR-Code für die Filiale.

## Entscheidung
- Im Bestellpult einer **versendeten** Bestellung gibt es den Bereich „Rücksendung“ mit
  dem Knopf „Retourenlabel erstellen“ (alle, die Pakete packen dürfen). Absender ist die
  Lieferadresse der Bestellung, Empfänger die Werkstatt (über die Empfänger-ID von DHL).
- DHL antwortet mit Sendungsnummer, PDF und QR-Code (`labelType=BOTH`). Beides wird in
  `sales.return_labels` gespeichert (Migration 0048), mehrere je Bestellung möglich.
- Das Ereignis `sales.order.return_label_booked` lässt den Worker dem Kunden eine Mail mit
  PDF und QR-Code schicken. eBay-Bestellungen bekommen keine Mail; das Label wird im
  Stellwerk geöffnet und über eBay geschickt.
- Einschalten über `MB_DHL_RETURN_RECEIVER_ID` (Empfänger-ID aus dem
  Geschäftskundenportal). Leer: keine Retourenlabels, das Bestellpult zeigt einen Hinweis.
  Gleicher API-Schlüssel und Systembenutzer wie beim Versand; die App im
  Entwicklerportal braucht zusätzlich die Returns API. `MB_DHL_MODE=test` zeichnet
  Testlabels, `sandbox` nutzt DHLs Sandbox mit Empfänger `deu`.

## Folgen
- Stornieren kennt die Returns API nicht. Ob ungenutzte Labels etwas kosten, regelt der
  DHL-Vertrag (üblich: Abrechnung erst bei Einlieferung).
- Offen: Retouren aus dem Ausland (Zollangaben) und eine Retourenseite für Kunden zum
  Selbstbuchen.
