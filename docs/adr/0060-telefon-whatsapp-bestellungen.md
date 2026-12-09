# ADR 0060: Bestellungen per Telefon und WhatsApp aufnehmen

Status: angenommen · 09.12.2026

## Kontext
Kunden bestellen oft am Telefon oder im WhatsApp-Chat. Bisher gab es nur das Messe-iPad
(ADR 0058), auf dem der Kunde selbst bestellt. Das Team braucht einen eigenen Weg im
Stellwerk, und in „Verkäufe“ sollen diese Bestellungen getrennt sichtbar sein.

## Entscheidung
- Neue Stellwerk-Seite „Bestellung aufnehmen“ (`/admin/bestellung-aufnehmen`, Inhaber und
  Mitarbeiter). Sie nutzt Katalog, Auswahl und Preise des Messe-iPads, auf einer Seite:
  Kanal (Telefon/WhatsApp), Modelle, Kunde mit Lieferadresse und Telefonnummer
  (freiwillig), Bezahlung.
- API `/admin/phone-orders` (Optionen, Preise, Bestellung). Die Bestellung ist eine
  normale Shop-Bestellung mit `orders.taken_via` (`phone`/`whatsapp`) und
  `orders.contact_phone` (Migration 0051). Bestellliste und -seite zeigen „Telefon“ bzw.
  „WhatsApp“, die Nummer steht beim Kunden.
- Bezahlung: Vorkasse (wie ADR 0022, mit Erinnerung an Tag 7) oder „Online per Link“:
  keine Zahlung gewählt, die Eingangsbestätigung enthält „Jetzt bezahlen“ (24 Stunden).
  Kauf auf Rechnung gibt es bewusst noch nicht (Versand vor Zahlung bräuchte einen
  eigenen Ablauf).
- Die Eingangsbestätigung dankt „für deine Bestellung am Telefon / per WhatsApp“.
- „Verkäufe“ hat die Kanäle `phone` und `whatsapp` (Telefon, WhatsApp).
