# ADR 0058: Messe-iPad, Kunden bestellen am Stand selbst

Status: angenommen · 07.12.2026

## Kontext
Auf Messen wollen Kunden Modelle bestellen, die erst gefertigt oder später verschickt
werden. Bisher schrieb das Team das auf. Künftig liegt ein iPad am Stand, auf dem der
Kunde selbst Modelle wählt, Name, E-Mail und Adresse eintippt und bestellt. Das iPad darf
dabei nichts anderes vom Stellwerk zeigen.

## Entscheidung
- Ein Mitarbeiter öffnet im Stellwerk „Messe-iPad“ und tippt „Messe-iPad starten“
  (`POST /admin/kiosk`). Das Gerät bekommt das Cookie `mb_kiosk` (16 Stunden, HttpOnly,
  SameSite=strict; gespeichert wird nur der Hash in `sales.kiosks`, Migration 0048).
  Gleich danach meldet die Seite den Mitarbeiter auf dem Gerät ab: Ohne `mb_admin`
  erreicht der Kunde nichts vom Stellwerk.
- Das Kiosk-Cookie öffnet nur `/api/v1/kiosk` (Status, Preise, Bestellung). Die Seite
  `/messe-bestellung` steht außerhalb von Shop und Stellwerk, ohne Navigation.
  „Beenden“ (`DELETE /kiosk`) sperrt das Gerät wieder.
- Die Bestellung ist eine normale Shop-Bestellung (Kanal shop) mit
  `orders.taken_at_fair`; in „Verkäufe“ zählt sie als Messe. Ein Warenkorb des Shops
  wird nicht angelegt, die Zeilen kommen mit der Anfrage, Preise nimmt der Server.
- Bezahlen wählt der Kunde: am Stand (neuer Zahlungsweg `stand`, Karte über den
  SumUp-Kartenleser oder bar) oder per Überweisung (wie ADR 0022). Beide bucht das Team
  von Hand mit demselben Knopf („Am Stand bezahlt“ bzw. „Überweisung eingegangen“).
  Zahlung am Stand bekommt keine Zahlungserinnerung, hat aber dieselbe Frist von zehn
  Tagen; Erstattungen laufen von Hand.

- Sonderwunsch: Gibt es ein Modell nicht im Shop, beschreibt der Kunde es frei (Text,
  Name, E-Mail, Telefon freiwillig), ohne Preis und ohne Bestellung
  (`POST /kiosk/wishes`, Tabelle `sales.fair_wishes`). Das Team sieht die Wünsche auf
  „Messe-iPad“, offene zuerst, und hakt sie nach der Antwort als erledigt ab. Der Kunde
  bekommt eine Eingangsbestätigung per E-Mail mit seinem Wunschtext.

## Folgen
- Am Stand nicht doppelt buchen: Den Kartenleser-Betrag nicht zusätzlich über die Kasse
  (ADR 0041) einem Artikel zuordnen, sonst zählt der Verkauf zweimal.
- Tipp fürs iPad: „Geführter Zugriff“ hält Safari im Vordergrund.
- Sonderwünsche kommen auch aus dem Shop (Formular auf „Sonderanfertigung“, mit Bot-Falle
  und Ratenbegrenzung) und vom Telefon/WhatsApp (Stellwerk „Sonderwünsche“ → notieren).
  `fair_wishes.source` (fair/shop/phone, Migration 0053), `kiosk_id` nur bei Messe. Die
  Bestätigungsmail passt ihren ersten Satz an die Herkunft an; ein Wunsch aus dem Shop geht
  zusätzlich als Mail ans Team (Impressum-Adresse), weil ihn niemand entgegengenommen hat.
