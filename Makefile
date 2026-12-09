# Entry points for running and checking the Modellbahn-Shop. `make` lists all targets.
# Stack targets use Docker Compose; quality targets run uv (backend) and npm (frontend) locally.

SHELL := /bin/bash
.SHELLFLAGS := -euo pipefail -c
.DEFAULT_GOAL := help
# Several targets write files that others read (openapi, client, check-contract); keep the order.
.NOTPARALLEL:
MAKEFLAGS += --no-print-directory

COMPOSE ?= docker compose
PYTHON ?= python3
BACKEND := backend
FRONTEND := frontend
OPENAPI := $(FRONTEND)/openapi.json
GENERATED_CLIENT := $(FRONTEND)/src/lib/api/generated
# Written by npm on every install, so it is newer than package-lock.json after `npm ci`.
NODE_MODULES := $(FRONTEND)/node_modules/.package-lock.json

EXPORT_OPENAPI = cd $(BACKEND) && uv run python -m modellbahn.cli export-openapi --output ../$(OPENAPI)
GENERATE_CLIENT = cd $(FRONTEND) && npm run client

# make logs [SERVICE=worker]
SERVICE ?=
# make staff EMAIL=... NAME="..." [ROLE=owner|staff|packer]
ROLE ?= owner

.PHONY: help up down logs dev-db test lint fmt typecheck migrate openapi client staff staff-list staff-delete staff-2fa-reset \
	catalog-import gallery-colors dhl-check sicherung-pruefen sicherheit-pruefen ssh-nur-schluessel smoke check \
	check-build check-contract check-compose

help: ## Diese Übersicht
	@awk 'BEGIN { FS = ":.*## " } /^[a-z-]+:.*## / { printf "  %-10s %s\n", $$1, $$2 }' $(MAKEFILE_LIST)

# Compose needs .env to resolve docker-compose.yml, even for `down` and `logs`.
.env:
	cp .env.example .env
	@echo "Hinweis: .env aus .env.example angelegt. Die Werte taugen nur für die lokale Entwicklung."

# Frontend dependencies are (re)installed whenever package-lock.json has changed.
$(NODE_MODULES): $(FRONTEND)/package-lock.json
	cd $(FRONTEND) && npm ci
	touch $@

# --- Stack ------------------------------------------------------------------------------

up: .env ## Gesamten Stack bauen und starten (https://localhost)
	$(COMPOSE) up --detach --build --wait
	@echo
	@echo "  Shop:     https://localhost"
	@echo "  Admin:    https://localhost/admin   (Zugang: make staff EMAIL=... NAME=\"...\")"
	@echo "  Mailpit:  http://localhost:8025"

down: .env ## Stack stoppen (Daten bleiben erhalten)
	$(COMPOSE) down

logs: .env ## Logs verfolgen; nur ein Dienst: make logs SERVICE=worker
	$(COMPOSE) logs --follow --tail=100 $(SERVICE)

dev-db: .env ## Nur Datenbank und Mailpit starten (Entwicklung ohne Docker)
	$(COMPOSE) up --detach --wait db mailpit

migrate: .env ## Migrationen auf die Datenbank im Stack anwenden
	$(COMPOSE) run --rm --build migrate

# The values travel as environment variables, so quotes in a name cannot break the command.
staff: export STAFF_EMAIL = $(EMAIL)
staff: export STAFF_NAME = $(NAME)
staff: export STAFF_ROLE = $(ROLE)
staff: .env ## Mitarbeiterkonto anlegen: make staff EMAIL=... NAME="..." [ROLE=owner]
	$(if $(and $(EMAIL),$(NAME)),,$(error Aufruf: make staff EMAIL=chef@example.de NAME="Vorname Nachname" [ROLE=owner|staff|packer]))
	$(COMPOSE) run --rm api python -m modellbahn.cli create-staff \
		--email "$$STAFF_EMAIL" --name "$$STAFF_NAME" --role "$$STAFF_ROLE"

staff-list: .env ## Aktive Mitarbeiterkonten anzeigen
	$(COMPOSE) run --rm api python -m modellbahn.cli list-staff

staff-role: export STAFF_EMAIL = $(EMAIL)
staff-role: export STAFF_ROLE = $(ROLE)
staff-role: .env ## Rolle ändern: make staff-role EMAIL=... ROLE=owner|staff|packer|partner
	$(if $(and $(EMAIL),$(ROLE)),,$(error Aufruf: make staff-role EMAIL=adresse@example.de ROLE=partner))
	$(COMPOSE) run --rm api python -m modellbahn.cli set-staff-role --email "$$STAFF_EMAIL" --role "$$STAFF_ROLE"

staff-delete: export STAFF_EMAIL = $(EMAIL)
staff-delete: .env ## Mitarbeiterkonto löschen: make staff-delete EMAIL=...
	$(if $(EMAIL),,$(error Aufruf: make staff-delete EMAIL=adresse@example.de))
	$(COMPOSE) run --rm api python -m modellbahn.cli delete-staff --email "$$STAFF_EMAIL"

staff-2fa-reset: export STAFF_EMAIL = $(EMAIL)
staff-2fa-reset: .env ## Zwei-Faktor entfernen (Handy verloren): make staff-2fa-reset EMAIL=...
	$(if $(EMAIL),,$(error Aufruf: make staff-2fa-reset EMAIL=adresse@example.de))
	$(COMPOSE) run --rm api python -m modellbahn.cli reset-2fa --email "$$STAFF_EMAIL"

gallery-colors: .env ## Fotos ihrer Farbe zuordnen, wo der Bildtext sie nennt („Modell, Rot“)
	$(COMPOSE) run --rm api python -m modellbahn.cli gallery-colors

# make dhl-check [SANDBOX=1]: DHL checks two sample parcels and books nothing (ADR 0023);
# SANDBOX=1 tries DHL's sandbox and books and cancels one test label there.
dhl-check: .env ## DHL-Zugang prüfen, ohne Label: make dhl-check [SANDBOX=1]
	$(COMPOSE) run --rm api python -m modellbahn.cli dhl-check $(if $(SANDBOX),--sandbox --buchen)

sicherheit-pruefen: ## Sicherheit des Servers prüfen (SSH, Firewall, Updates), ändert nichts
	./scripts/sicherheit_pruefen.sh

# Turns off password logins for SSH. Refuses without a key for root, so nobody is locked out;
# open connections stay. sshd reads the first value, hence a file sorted before cloud-init's.
ssh-nur-schluessel: ## SSH nur noch mit Schlüssel (vorher prüfen, dass der Schlüssel klappt)
	@test -s /root/.ssh/authorized_keys || { echo "Kein SSH-Schlüssel für root hinterlegt: abgebrochen."; exit 1; }
	printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin prohibit-password\n' \
		> /etc/ssh/sshd_config.d/10-nur-schluessel.conf
	sshd -t
	systemctl reload ssh 2>/dev/null || systemctl reload sshd
	@echo "✓ SSH nur noch mit Schlüssel. Dieses Fenster offen lassen und in einem zweiten testen: ssh root@…"

# Restores the latest offsite backup into a throwaway database next to the running shop and
# counts what came back (scripts/sicherung_pruefen.sh, ADR 0025). Root only, on the server.
sicherung-pruefen: .env ## Sicherung außer Haus zur Probe wiederherstellen (der Shop läuft weiter)
	./scripts/sicherung_pruefen.sh

catalog-import: .env ## Startbestand des Katalogs einspielen (wiederholbar, legt nur Entwürfe an)
	$(COMPOSE) run --rm api python -m modellbahn.cli import-catalog seed/startbestand.json

# Drives the demo through Caddy (scripts/smoke_e2e.py). Each run creates a throwaway staff
# account with a random password, and HTTPS is verified against Caddy's internal root CA.
smoke: .env ## End-to-End-Test gegen den laufenden Stack (vorher: make up)
	@workdir="$$(mktemp -d)"; trap 'rm -rf "$$workdir"' EXIT; \
	if ! $(COMPOSE) exec -T caddy cat /data/caddy/pki/authorities/local/root.crt \
		> "$$workdir/caddy-root.crt" 2>/dev/null; then \
		echo "Kein Zertifikat von Caddy: Läuft der Stack (make up) mit CADDY_TLS=internal?" >&2; \
		exit 1; \
	fi; \
	export SMOKE_STAFF_EMAIL="smoke-$$(date +%s)-$$RANDOM@example.com"; \
	export SMOKE_STAFF_PASSWORD="$$($(PYTHON) -c 'import secrets; print(secrets.token_urlsafe(24))')"; \
	printf '%s\n' "$$SMOKE_STAFF_PASSWORD" | $(COMPOSE) exec -T api python -m modellbahn.cli \
		create-staff --email "$$SMOKE_STAFF_EMAIL" --name "Smoke-Test" --role staff --password-stdin; \
	export SMOKE_OWNER_EMAIL="smoke-owner-$$(date +%s)-$$RANDOM@example.com"; \
	export SMOKE_OWNER_PASSWORD="$$($(PYTHON) -c 'import secrets; print(secrets.token_urlsafe(24))')"; \
	printf '%s\n' "$$SMOKE_OWNER_PASSWORD" | $(COMPOSE) exec -T api python -m modellbahn.cli \
		create-staff --email "$$SMOKE_OWNER_EMAIL" --name "Smoke-Inhaber" --role owner --password-stdin; \
	$(PYTHON) scripts/smoke_e2e.py --ca-file "$$workdir/caddy-root.crt"

# --- Code quality -----------------------------------------------------------------------

test: $(NODE_MODULES) ## Tests von Backend und Frontend
	cd $(BACKEND) && uv run pytest
	cd $(FRONTEND) && npm test

lint: $(NODE_MODULES) ## Linter, Formatprüfung und Architekturregeln
	cd $(BACKEND) && uv run ruff check
	cd $(BACKEND) && uv run ruff format --check
	cd $(BACKEND) && uv run lint-imports
	cd $(FRONTEND) && npm run lint

fmt: $(NODE_MODULES) ## Code formatieren und automatisch behebbare Lint-Fehler beheben
	cd $(BACKEND) && uv run ruff check --fix
	cd $(BACKEND) && uv run ruff format
	cd $(FRONTEND) && npm run lint -- --fix

typecheck: $(NODE_MODULES) ## Typprüfung (mypy --strict, tsc)
	cd $(BACKEND) && uv run mypy src tests
	cd $(FRONTEND) && npm run typecheck

openapi: ## OpenAPI-Schema des Backends nach frontend/openapi.json exportieren
	$(EXPORT_OPENAPI)

client: openapi $(NODE_MODULES) ## API-Client des Frontends aus dem OpenAPI-Schema erzeugen
	$(GENERATE_CLIENT)

# Like CI, the checks must not silently rewrite uv.lock.
check: export UV_LOCKED := 1
check: lint typecheck test check-build check-contract check-compose ## Alles, was die CI prüft

check-build: $(NODE_MODULES)
	cd $(FRONTEND) && npm run build

# Regenerates schema and client and fails if that changed anything in the working tree.
check-contract: $(NODE_MODULES)
	@snapshot="$$(mktemp -d)"; trap 'rm -rf "$$snapshot"' EXIT; \
	cp $(OPENAPI) "$$snapshot/openapi.json"; \
	cp -R $(GENERATED_CLIENT) "$$snapshot/generated"; \
	($(EXPORT_OPENAPI)); \
	($(GENERATE_CLIENT)); \
	if ! diff -u "$$snapshot/openapi.json" $(OPENAPI) \
		|| ! diff -ru "$$snapshot/generated" $(GENERATED_CLIENT); then \
		echo "openapi.json oder der API-Client waren veraltet und wurden neu erzeugt: prüfen und committen." >&2; \
		exit 1; \
	fi

# Compose file, Caddyfile and both images, exactly as in the CI job "compose".
check-compose:
	$(COMPOSE) --env-file .env.example config --quiet
	$(COMPOSE) --file docker-compose.yml --file docker-compose.prod.yml --env-file .env.example config --quiet
	for script in scripts/*.sh; do bash -n "$$script"; done
	docker run --rm --volume "$(CURDIR)/Caddyfile:/etc/caddy/Caddyfile:ro" caddy:2-alpine \
		caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
	$(COMPOSE) --env-file .env.example build
