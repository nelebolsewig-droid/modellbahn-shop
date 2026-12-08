#!/usr/bin/env bash
#
# Security check of the server, run by hand as root with `make sicherheit-pruefen`
# (docs/BETRIEB.md, "Sicherheit prüfen"). Reads only, changes nothing. For every point it
# prints ✓ or ✗ in German and, for ✗, the one command that fixes it.
#
# Exit status 0 only if every point is ✓.

set -uo pipefail

cd "$(dirname "$0")/.."

FAILED=0
ok() { printf '  ✓ %s\n' "$1"; }
bad() {
  printf '  ✗ %s\n' "$1"
  printf '      → %s\n' "$2"
  FAILED=$((FAILED + 1))
}

if [[ $EUID -ne 0 ]]; then
  echo "Bitte als root ausführen (auf dem Server: sudo make sicherheit-pruefen)." >&2
  exit 2
fi

echo "Sicherheit des Servers"
echo

# ── SSH ──────────────────────────────────────────────────────────────────────
sshd_value() { sshd -T 2>/dev/null | awk -v key="$1" '$1 == key { print $2; exit }'; }
if [[ "$(sshd_value passwordauthentication)" == "no" ]]; then
  ok "SSH: Anmeldung nur mit Schlüssel, nicht mit Passwort"
else
  bad "SSH: Anmeldung mit Passwort ist erlaubt (Angreifer können Passwörter durchprobieren)" \
    "erst prüfen, dass der Schlüssel klappt, dann: make ssh-nur-schluessel"
fi
case "$(sshd_value permitrootlogin)" in
  no | prohibit-password | without-password) ok "SSH: root nur mit Schlüssel" ;;
  *) bad "SSH: root darf sich mit Passwort anmelden" "make ssh-nur-schluessel" ;;
esac

# ── Firewall and brute-force protection ─────────────────────────────────────
if ufw status 2>/dev/null | grep -q '^Status: active'; then
  ok "Firewall (ufw) ist an"
else
  bad "Firewall (ufw) ist aus" "ufw --force enable"
fi
if systemctl is-active --quiet fail2ban 2>/dev/null; then
  ok "fail2ban sperrt Angreifer nach Fehlversuchen bei SSH"
else
  bad "fail2ban läuft nicht" "apt-get install -y fail2ban"
fi

# Ports that answer from outside: only 22, 80 and 443 should.
open_ports="$(ss -Htlnu 2>/dev/null | awk '{ print $5 }' \
  | grep -vE '^(127\.|\[::1\]|::1)' | sed -E 's/.*:([0-9]+)$/\1/' | sort -un | tr '\n' ' ')"
unexpected=""
for port in $open_ports; do
  case "$port" in 22 | 80 | 443 | 53) ;; *) unexpected+="$port " ;; esac
done
if [[ -z "$unexpected" ]]; then
  ok "Von außen offen nur SSH, HTTP, HTTPS"
else
  bad "Weitere Ports offen: $unexpected" "Claude die Ausgabe von 'ss -tlnp' zeigen"
fi

# ── Updates ──────────────────────────────────────────────────────────────────
if systemctl is-enabled --quiet unattended-upgrades 2>/dev/null; then
  ok "Sicherheitsupdates werden automatisch eingespielt"
else
  bad "Automatische Sicherheitsupdates sind aus" \
    "dpkg-reconfigure -f noninteractive unattended-upgrades"
fi
if [[ -f /var/run/reboot-required ]]; then
  bad "Ein Update wartet auf einen Neustart" \
    "nachts neu starten: reboot (der Shop startet von selbst wieder)"
else
  ok "Kein Neustart offen"
fi

# ── Secrets ──────────────────────────────────────────────────────────────────
if [[ -f .env ]]; then
  mode="$(stat -c '%a' .env)"
  if [[ "$mode" == "600" || "$mode" == "400" ]]; then
    ok ".env (Schlüssel und Passwörter) ist nur für root lesbar"
  else
    bad ".env ist für andere Benutzer lesbar (Rechte $mode)" "chmod 600 .env"
  fi
fi

echo
if [[ $FAILED -eq 0 ]]; then
  echo "Alles in Ordnung."
else
  echo "$FAILED Punkt(e) offen. Befehle einzeln eintippen, danach erneut prüfen."
fi
[[ $FAILED -eq 0 ]]
