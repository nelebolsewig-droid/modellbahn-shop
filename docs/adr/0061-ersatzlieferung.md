# ADR 0061: Ersatzlieferung mit neuem Versandlabel

Status: angenommen · 09.12.2026

## Kontext
Ein Kunde meldet einen Transportschaden (oder das Paket kommt nie an). Die Werkstatt
schickt dasselbe Modell kostenlos noch einmal. Das Versandlabel der Bestellung ist
verbraucht, und eine versendete Bestellung bekam bisher kein zweites Label (ADR 0023:
höchstens ein gültiges Label je Bestellung, nur für bezahlte Bestellungen).

## Entscheidung
- Im Bestellpult einer **versendeten** Bestellung gibt es den Bereich „Ersatzlieferung“
  mit dem Knopf „Ersatzlieferung / neues Label“ (alle, die Pakete packen dürfen). Grund
  (Transportschaden, Paket verloren, Falsch geliefert, Sonstiges), freiwilliger Vermerk,
  Gewicht.
- Das Label wird wie ein normales Versandlabel bei DHL gebucht (an die Lieferadresse) und
  in `sales.replacement_labels` gespeichert (Migration 0052), mehrere je Bestellung
  möglich. Die Liste am Bestellpult ist zugleich der Vermerk an der Bestellung.
- Bestellung, Betrag, Rechnung und das ursprüngliche Label bleiben unverändert; der Kunde
  zahlt nichts.
- Das Ereignis `sales.order.replacement_shipped` lässt den Worker (Häkchen „aus dem Lager
  ausbuchen“, Standard an) je verschicktem Stück das älteste freie Stück desselben Modells
  als *beschädigt* ausbuchen, mit dem Vermerk „Ersatzlieferung MB-…, Sendung …“. Liegt
  nichts auf Lager, wird nichts ausgebucht. Ein zweiter Lauf desselben Ereignisses bucht
  nichts doppelt (der Vermerk ist eindeutig).

## Folgen
- Keine eigene Kundenmail; die neue Sendungsnummer steht im Stellwerk und kann dem Kunden
  mitgeteilt werden.
