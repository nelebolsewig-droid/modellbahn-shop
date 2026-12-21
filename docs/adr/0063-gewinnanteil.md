# 0063 – Gewinnanteil der Beteiligten im Stellwerk

Status: angenommen (21.12.2026)

## Kontext

Laut Gewinnbeteiligungsvertrag (gültig ab 18.11.2026) bekommen Nele und Hannes je 20 % des
Gewinns, monatlich als Abschlag bis zum 15. des Folgemonats (§ 5). Verluste werden mit
späteren Gewinnen verrechnet (§ 6). Johann brauchte einen Weg, den Betrag centgenau zu sehen.

## Entscheidung

- Seite `/admin/gewinnanteil`, nur Rolle `owner` (Backend `OwnerOnly`, Navigation `OWNER_ROLES`).
- Einnahmen kommen aus dem Shop selbst: bezahlte, nicht stornierte Bestellungen
  (`total_cents`, also mit Versand; Shop, eBay, Telefon, Messe-iPad) plus außer Haus
  verkaufte Stücke (Preis wie auf der Seite Verkäufe). Darin 19 % USt werden herausgerechnet.
- Ausgaben trägt ein Inhaber ein (Tabelle `sales.expenses`, Migration 0054): Datum, Art,
  Bruttobetrag laut Beleg, USt 19/7/0 %. Netto = brutto − enthaltene USt.
- Gewinn = Einnahmen netto − Ausgaben netto; Verlustvortrag ab November 2026;
  Anteil = 20 % der Grundlage, kaufmännisch auf den Cent gerundet; der Rest bleibt beim Unternehmen.
- Im November zählt erst ab dem 18.11.

## Folgen

Die Werte sind Abschläge. Die Jahresabrechnung des Steuerberaters bleibt maßgeblich.
Noch nicht berücksichtigt: Teilerstattungen nach Widerruf, Gewerbesteuer, Abschreibungen.
