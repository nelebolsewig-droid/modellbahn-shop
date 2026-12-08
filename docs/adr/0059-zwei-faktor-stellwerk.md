# ADR 0059: Zwei-Faktor-Anmeldung im Stellwerk

Status: angenommen · 08.12.2026

## Kontext
Wer das Passwort eines Mitarbeiters kennt (Phishing, wiederverwendetes Passwort,
Schadsoftware), kommt bisher ins Stellwerk und kann Bestellungen, Kundendaten und
Erstattungen sehen und ändern. Die Inhaber hatten in einer anderen Firma bereits
Angriffe.

## Entscheidung
- Zweiter Faktor per Authenticator-App (TOTP, RFC 6238: 6 Ziffern, 30 Sekunden,
  SHA-1, ±1 Schritt), eigene kleine Umsetzung in `platform/totp.py`, QR-Code mit
  `segno` (schon im Projekt). Keine SMS, keine Mail-Codes.
- Freiwillig je Konto, eingerichtet im Stellwerk (Knopf „Zwei-Faktor einrichten“):
  `POST /admin/auth/totp/setup` erzeugt Schlüssel + QR und speichert nichts;
  `PUT /admin/auth/totp` speichert ihn erst mit passendem Code und Passwort und beendet
  alle anderen Sitzungen. Ausschalten (`POST /admin/auth/totp/disable`) braucht Code
  und Passwort.
- Anmeldung: richtiges Passwort ohne Code → 401 `totp_required`, die Seite fragt den
  Code und schickt alles erneut. Ein falscher Code zählt wie ein falsches Passwort zur
  Sperre (5 Fehlversuche). Ein Code gilt nur einmal (`totp_last_step`).
- Handy verloren: `make staff-2fa-reset EMAIL=…` auf dem Server (CLI `reset-2fa`),
  beendet die Sitzungen. `make staff-list` zeigt, wer 2FA hat.
- Der Schlüssel liegt im Klartext in `identity.accounts.totp_secret` (Migration 0050).
  Wer die Datenbank liest, hat ohnehin alles; die Sicherung außer Haus ist verschlüsselt.

## Folgen
- Kunden-Konten im Shop bleiben ohne zweiten Faktor.
- Pflicht für alle Mitarbeiter ist ein späterer Schritt, sobald alle eingerichtet sind.
