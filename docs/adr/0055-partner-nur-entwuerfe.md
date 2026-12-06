# ADR 0055: Partner pflegen nur Entwürfe

Status: angenommen · 06.12.2026

## Kontext
Ein Partner-Label hatte ein normales Mitarbeiterkonto im Stellwerk und hat Modelle selbst
veröffentlicht, obwohl sie noch nicht lieferbar waren. Wir haben uns mit dem Partner
geeinigt: Er legt Entwürfe an, in den Shop stellt sie die Werkstatt.

## Entscheidung
- Neue Rolle `partner` (Migration 0045). Partner dürfen Modelle anlegen und Entwürfe
  bearbeiten: Texte, Maßstäbe, Ausführungen, Preise, Fotos (Hochladen ins Fotostudio
  eingeschlossen). Die Liste der Modelle sehen sie ganz.
- Was im Shop oder archiviert ist, ändern sie nicht (403 `drafts_only`). Veröffentlichen,
  „Fertige Entwürfe in den Shop“, Archivieren, Löschen, Kategorien und Maßstäbe bleiben
  bei Inhaber und Mitarbeitern (403 `insufficient_role`).
- Alles andere (Bestellungen, Lager, Fertigung, eBay, Heute) ist für Partner gesperrt,
  auch der Live-Feed `/admin/events`, weil er Kunden und Bestellungen nennt. Im Stellwerk
  sehen Partner nur „Modelle“; „Neues Modell“ endet nach dem ersten Schritt auf der Seite
  des Entwurfs.
- Die Rolle wechselt per CLI: `modellbahn.cli set-staff-role --email … --role partner`.
  Dabei enden die Anmeldungen des Kontos; das letzte Inhaberkonto bleibt Inhaber.

## Folgen
- Partner sehen auch die Entwürfe der Werkstatt und können sie bearbeiten. Eigene
  Entwürfe je Konto bräuchten einen Besitzer am Produkt; bisher nicht nötig.
- Fotos im Entwurf erscheinen beim Partner nach dem Neuladen (kein Live-Feed).
