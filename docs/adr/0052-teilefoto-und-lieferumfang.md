# ADR 0052: Teilefoto aus der STL, Lieferumfang beim Bausatz

Status: angenommen · 29.11.2026 · ergänzt ADR 0017 (Stücklisten) und ADR 0050

## Kontext
Kundinnen sollen beim Bausatz sehen, was im Karton liegt. Die Stückliste kennt die Teile,
aber es gab kein Bild davon. Das Vorschaubild in der .ctb zeigt die ganze Druckplatte in
Chitubox-Blau mit Stützen und taugt nicht für den Shop (Nele hat die STL gewählt).

## Entscheidung
- **Am Teil im Stellwerk „STL“ hochladen.** Der Browser rendert die STL mit three.js zu
  einem grauen Resin-Foto (Dreiviertelansicht, transparenter Hintergrund, 1600 px) und
  lädt es als gewöhnliches Bild hoch (ohne Fotostudio). Der Server rendert nichts: kein
  Speicher auf dem 4-GB-VPS, kein Blender.
- Das Teil merkt sich das Bild (`manufacturing.parts.photo_asset_id`, Migration 0040).
- **Produktseite:** Ist „Bausatz“ gewählt und hat der Maßstab eine Stückliste, steht in den
  Eckdaten „Lieferumfang: n Teile“ und darunter ein Abschnitt mit jedem Teil, seinem Foto
  und seiner Stückzahl (`kit_parts` je Maßstab in `GET /store/products/{slug}`).
- Decals sind kein Bausatz: Shop, Warenkorb und Bestellzeile nennen bei Produkten unter
  „Decals“ keine Ausführung.

## Folgen
- Ein Teil ohne STL erscheint im Lieferumfang mit „Foto folgt“.
- Eine neue STL ersetzt das Foto; das alte Bild bleibt in der Mediathek.
