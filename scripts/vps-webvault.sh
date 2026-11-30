#!/usr/bin/env bash
# Réduit - installa/aggiorna il web vault brandizzato sulla VPS.
# Uso (root):  bash vps-webvault.sh            -> ultima release webvault-*
#              bash vps-webvault.sh <tag>      -> release specifica
#              bash vps-webvault.sh ripristina -> torna al web vault originale Vaultwarden
set -euo pipefail
REPO="infoserviceIT/reduit"; BASE="/opt/reduit"; COMPOSE="$BASE/docker-compose.yml"
MOUNT='      - ./web-vault:/web-vault:ro'
die(){ echo -e "\033[1;31mERRORE: $*\033[0m"; exit 1; }
[ "$(id -u)" -eq 0 ] || die "esegui come root"
[ -f "$COMPOSE" ] || die "$COMPOSE non trovato"
cd "$BASE"

if [ "${1:-}" = "ripristina" ]; then
  sed -i '\#- ./web-vault:/web-vault:ro#d' "$COMPOSE"
  docker compose up -d --force-recreate && echo "Web vault originale Vaultwarden ripristinato."; exit 0
fi

TAG="${1:-$(curl -fsSL "https://api.github.com/repos/$REPO/releases?per_page=30" \
  | python3 -c 'import json,sys; print(next(r["tag_name"] for r in json.load(sys.stdin) if r["tag_name"].startswith("webvault-")))')}"
[ -n "$TAG" ] || die "nessuna release webvault trovata"
echo "==> Release: $TAG"

TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
URL="https://github.com/$REPO/releases/download/$TAG"
curl -fsSL "$URL/reduit-webvault.tar.gz" -o "$TMP/wv.tar.gz"
curl -fsSL "$URL/reduit-webvault.tar.gz.sha256" -o "$TMP/wv.sha256"
(cd "$TMP" && sed 's#  .*#  wv.tar.gz#' wv.sha256 | sha256sum -c -) || die "checksum non valido"
tar -xzf "$TMP/wv.tar.gz" -C "$TMP"
[ -f "$TMP/web-vault/index.html" ] || die "pacchetto non valido"

rm -rf web-vault.old; [ -d web-vault ] && mv web-vault web-vault.old
mv "$TMP/web-vault" web-vault
echo "$TAG" > web-vault/REDUIT_RELEASE

grep -qF -- "$MOUNT" "$COMPOSE" || sed -i "\#- ./data:/data#a\\$MOUNT" "$COMPOSE"
grep -qF -- "$MOUNT" "$COMPOSE" || die "impossibile aggiungere il volume web-vault al compose"
docker compose up -d --force-recreate   # ricrea il container: il bind mount deve puntare alla nuova cartella
sleep 4
curl -fsS http://127.0.0.1:8090/alive >/dev/null && echo -e "\033[1;32m✔ Web vault Réduit $TAG attivo: https://reduit.infoservicelab.it\033[0m (ricarica la pagina con Ctrl+F5)"
