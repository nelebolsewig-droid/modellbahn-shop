# ADR 0041: Vorbestellen und „Auf Wunsch gefertigt“

Status: angenommen · 29.11.2026 · ergänzt ADR 0029

## Kontext

Über den Bestand hinaus wird jede Ausführung nachgefertigt (ADR 0029); der Shop schrieb
„Fertigung nach Bestellung“. Die Inhaber wollen zwei Fälle unterscheiden:

- Modelle, die wir schnell nachdrucken: **„Auf Wunsch gefertigt“**.
- Was es noch nicht gibt und lange dauert (Decals, die noch in den Druck gehen; Modelle mit
  langem Zusammenbau): **„Vorbestellen“**, mit dem Tag, ab dem es voraussichtlich lieferbar ist.

## Entscheidung

- Je Ausführung `preorder` (an/aus) und `available_from` (Datum, optional); Migration 0039.
  Nur nachgefertigte Ausführungen können Vorbestellung sein, nur Vorbestellungen ein Datum
  haben (Datenbankregeln). „Nicht nachfertigen“ nimmt beides weg.
- **Decals** sind beim Anlegen Vorbestellung (Ausführung `decal`); vorhandene Decals stellt
  die Migration um. Im Stellwerk (Modell → Maßstäbe) wählt man je Ausführung „Auf Wunsch
  gefertigt“ oder „Vorbestellen“ und dazu das Datum.
- **Lager zuerst:** Liegt etwas im Lager, ist es „Sofort lieferbar“; erst darüber hinaus
  greift die Vorbestellung, wie bei ADR 0029.
- **Bezahlt wird beim Bestellen**, wie bei jeder Bestellung; Kasse, Bestellung und Mails
  bleiben. Damit sie die richtige Zeit nennen, zählt eine Vorbestellung mit Datum als
  Lieferzeit die Wochen bis dahin (1 bis 52, `preorder_lead_time`). Ist der Tag vorbei,
  gilt wieder die Lieferzeit.
- **Shop:** Abzeichen „Vorbestellung · voraussichtlich lieferbar ab 15. Januar 2027“ (ohne
  Datum: „Lieferzeit …“), Knopf „Vorbestellen“, im Warenkorb „1 sofort lieferbar, 2
  vorbestellt“. Sonst heißt es „Auf Wunsch gefertigt“.
- **Google:** Vorbestellung mit Datum ist im Feed `preorder` mit `availability_date`, im
  JSON-LD `PreOrder`; ohne Datum bleibt es wie „Auf Wunsch gefertigt“ (vorrätig mit
  Bearbeitungszeit), weil Google für `preorder` ein Datum verlangt.
