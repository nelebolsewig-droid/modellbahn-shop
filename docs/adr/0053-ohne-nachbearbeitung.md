# ADR 0053: Platten ohne Nachbearbeitung

Status: angenommen · 03.12.2026 · ändert ADR 0017 (Druckaufträge) und ADR 0049

## Kontext
Nach dem Druck ging jede Platte in die *Nachbearbeitung* und wartete dort, bis jemand die
guten Teile meldete. Das tat in der Werkstatt niemand. Die Platten stauten sich, und die
Morgenmail samt Telegram („Heute dran“) sowie „Heute“ im Stellwerk fragten jeden Tag nach
„Platten nacharbeiten“ und „gute Teile melden“.

## Entscheidung
- Der Weg einer Platte ist *wartet* → *druckt* → *fertig* (dazu *Fehldruck*, *abgebrochen*).
  Den Status `post_processing` gibt es nicht mehr, ebenso den Knopf „Abnehmen“ und
  `POST /print-jobs/{id}/take-off`.
- **Drucker-Brücke:** „Druck fertig“ schließt die Platte ab, alle Teile gut. Die Teile
  gehen wie bisher beim Fertigmelden in den Wareneingang. Eine missratene Platte meldet man
  vorher als Fehldruck.
- Von Hand bleibt „Fertig“ mit den guten Teilen je Teil.
- Morgenmail, Telegram und „Heute“ nennen keine Nachbearbeitung mehr; die Anzeigetafel
  der Druckerhalle hat fünf Felder.
- **Migration 0043:** Platten in der Nachbearbeitung werden *fertig* (alle Teile gut,
  fertig zum Zeitpunkt des Abnehmens). Ins Lager gebucht werden sie nicht: Sie sind längst
  verarbeitet, eine Buchung jetzt zeigte Bestand, den es nicht gibt.

## Folgen
- Weniger Nachrichten, keine liegengebliebenen Platten.
- Der Lagerbestand an Teilen wächst nun mit jedem gemeldeten Druck von selbst.
