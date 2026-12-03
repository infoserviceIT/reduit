#!/usr/bin/env bash
# =====================================================================
#  Réduit - installazione server (v2: default registrazioni CHIUSE, web vault brandizzato)
#  Prima installazione: REDUIT_SIGNUPS=true bash reduit-install.sh
#  Réduit - installazione server (Vaultwarden) su VPS Aruba
#  Dominio: reduit.infoservicelab.it  ->  94.177.201.193
#  Uso (come root):  bash reduit-install.sh
#  Idempotente: si può rilanciare senza danni.
# =====================================================================
set -euo pipefail

DOMAIN="reduit.infoservicelab.it"
BASE="/opt/reduit"
PORT_LOCAL="8090"                      # Vaultwarden ascolta solo in locale
LE_EMAIL="admin@infoservicelab.it"     # <-- email per Let's Encrypt (cambiala se serve)

log(){ echo -e "\n\033[1;36m==> $*\033[0m"; }
die(){ echo -e "\n\033[1;31mERRORE: $*\033[0m"; exit 1; }
[ "$(id -u)" -eq 0 ] || die "esegui come root"

# --- 1. Pacchetti base -------------------------------------------------
log "Pacchetti base"
apt-get update -qq
apt-get install -y -qq curl openssl argon2 sqlite3 ca-certificates >/dev/null

if ! command -v docker >/dev/null; then
  log "Installo Docker"
  curl -fsSL https://get.docker.com | sh
fi
docker compose version >/dev/null 2>&1 || die "manca il plugin 'docker compose'"

# --- 2. Admin token (hash Argon2) ---------------------------------------
mkdir -p "$BASE/data" "$BASE/backup"
chmod 700 "$BASE"
EXISTING_HASH=""
[ -f "$BASE/docker-compose.yml" ] && EXISTING_HASH="$(sed -n "s/^ *ADMIN_TOKEN: '\(.*\)'$/\1/p" "$BASE/docker-compose.yml" | sed 's/\$\$/$/g')"
if [ -f "$BASE/ADMIN_TOKEN.txt" ]; then
  # token in chiaro presente (prima installazione o rigenerazione richiesta): ne calcolo l'hash
  ADMIN_PLAIN="$(cat "$BASE/ADMIN_TOKEN.txt")"
  ADMIN_HASH="$(echo -n "$ADMIN_PLAIN" | argon2 "$(openssl rand -base64 32)" -e -id -k 65540 -t 3 -p 4)"
  TOKEN_MSG="Token admin   : $ADMIN_PLAIN   (salvalo in Réduit, poi: rm $BASE/ADMIN_TOKEN.txt)"
elif [ -n "$EXISTING_HASH" ]; then
  # token gia' configurato e file in chiaro cancellato: lo mantengo invariato
  ADMIN_HASH="$EXISTING_HASH"
  TOKEN_MSG="Token admin   : invariato (quello salvato in Réduit). Per generarne uno nuovo: REDUIT_NEW_TOKEN=1"
else
  ADMIN_HASH=""
fi
if [ -z "$ADMIN_HASH" ] || [ "${REDUIT_NEW_TOKEN:-0}" = 1 ]; then
  log "Genero un nuovo token per il pannello /admin"
  ADMIN_PLAIN="$(openssl rand -base64 48 | tr -d '\n/+=' | cut -c1-40)"
  echo "$ADMIN_PLAIN" > "$BASE/ADMIN_TOKEN.txt"; chmod 600 "$BASE/ADMIN_TOKEN.txt"
  ADMIN_HASH="$(echo -n "$ADMIN_PLAIN" | argon2 "$(openssl rand -base64 32)" -e -id -k 65540 -t 3 -p 4)"
  TOKEN_MSG="Token admin   : $ADMIN_PLAIN   (NUOVO: salvalo in Réduit, poi: rm $BASE/ADMIN_TOKEN.txt)"
fi
ADMIN_HASH_ESC="${ADMIN_HASH//\$/\$\$}"   # escape '$' per docker compose

# --- 3. docker-compose --------------------------------------------------
SIGNUPS="${REDUIT_SIGNUPS:-false}"
# web vault Réduit brandizzato (installato da scripts/vps-webvault.sh), se presente
WV_MOUNT=""; [ -f "$BASE/web-vault/index.html" ] && WV_MOUNT="      - ./web-vault:/web-vault:ro"
log "Scrivo $BASE/docker-compose.yml (SIGNUPS_ALLOWED=$SIGNUPS)"
cat > "$BASE/docker-compose.yml" <<EOF
services:
  reduit:
    image: vaultwarden/server:latest
    container_name: reduit
    restart: unless-stopped
    ports:
      - "127.0.0.1:${PORT_LOCAL}:80"
    volumes:
      - ./data:/data
${WV_MOUNT}
    env_file:
      - path: ./reduit.env
        required: false
    environment:
      DOMAIN: "https://${DOMAIN}"
      SIGNUPS_ALLOWED: "${SIGNUPS}"
      INVITATIONS_ALLOWED: "true"
      INVITATION_ORG_NAME: "Réduit - Infoservice"
      SHOW_PASSWORD_HINT: "false"
      PASSWORD_ITERATIONS: "600000"
      ADMIN_TOKEN: '${ADMIN_HASH_ESC}'
      LOGIN_RATELIMIT_MAX_BURST: "5"
      ADMIN_RATELIMIT_MAX_BURST: "3"
      IP_HEADER: "X-Real-IP"
      LOG_FILE: "/data/reduit.log"
      LOG_LEVEL: "warn"
      TZ: "Europe/Rome"
EOF
chmod 600 "$BASE/docker-compose.yml"

log "Avvio container"
cd "$BASE"
docker compose pull -q
docker compose up -d
sleep 5
curl -fsS "http://127.0.0.1:${PORT_LOCAL}/alive" >/dev/null && echo "Vaultwarden OK su 127.0.0.1:${PORT_LOCAL}" || die "il container non risponde: docker logs reduit"

# --- 3b. Modelli Réduit (admin/email): riallinea se il server Vaultwarden è stato aggiornato ---
TPL="$BASE/data/templates/.reduit-version"
if [ -f "$TPL" ]; then
  RUNVER="$(docker exec reduit /vaultwarden --version 2>/dev/null | head -1 | awk '{print $2}')"
  if [ "$(cat "$TPL")" != "$RUNVER" ]; then
    log "Server aggiornato a $RUNVER: riallineo i modelli Réduit"
    curl -fsSL https://raw.githubusercontent.com/infoserviceIT/reduit/main/scripts/vps-templates.sh | bash
  fi
fi

# --- 4. Reverse proxy HTTPS (rileva quello già in uso sulla 443) -------
log "Reverse proxy"
PROXY="none"
if systemctl is-active --quiet caddy 2>/dev/null; then PROXY="caddy"
elif systemctl is-active --quiet nginx 2>/dev/null; then PROXY="nginx"
elif ss -ltnp | grep -qE ':(80|443)\s'; then
  ss -ltnp | grep -E ':(80|443)\s'
  die "80/443 occupate da un processo non gestito (vedi sopra). Mandami questo output."
else PROXY="caddy-new"; fi
echo "Proxy: $PROXY"

case "$PROXY" in
  caddy|caddy-new)
    if [ "$PROXY" = "caddy-new" ]; then
      apt-get install -y -qq debian-keyring debian-archive-keyring apt-transport-https gnupg >/dev/null
      curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/gpg.key | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
      curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt > /etc/apt/sources.list.d/caddy-stable.list
      apt-get update -qq && apt-get install -y -qq caddy >/dev/null
      : > /etc/caddy/Caddyfile
    fi
    CF="/etc/caddy/Caddyfile"
    if ! grep -q "^${DOMAIN}" "$CF"; then
      cp "$CF" "$CF.bak.$(date +%s)"
      cat >> "$CF" <<EOF

${DOMAIN} {
	encode zstd gzip
	header {
		Strict-Transport-Security "max-age=31536000;"
		X-Content-Type-Options "nosniff"
		Referrer-Policy "same-origin"
		-Server
	}
	reverse_proxy 127.0.0.1:${PORT_LOCAL} {
		header_up X-Real-IP {remote_host}
	}
}
EOF
    fi
    caddy validate --config "$CF" --adapter caddyfile
    systemctl enable --now caddy && systemctl reload caddy
    ;;
  nginx)
    apt-get install -y -qq certbot python3-certbot-nginx >/dev/null
    NF="/etc/nginx/sites-available/reduit"
    cat > "$NF" <<EOF
server {
    listen 80;
    server_name ${DOMAIN};
    client_max_body_size 525M;
    location / {
        proxy_pass http://127.0.0.1:${PORT_LOCAL};
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
}
EOF
    ln -sf "$NF" /etc/nginx/sites-enabled/reduit
    nginx -t && systemctl reload nginx
    certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos -m "$LE_EMAIL" --redirect
    ;;
esac

# --- 5. Firewall (se ufw attivo) ---------------------------------------
if command -v ufw >/dev/null && ufw status | grep -q "Status: active"; then
  ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null
fi

# --- 6. Backup giornaliero (03:15, conserva 30 giorni) ------------------
log "Backup giornaliero"
cat > /usr/local/bin/reduit-backup.sh <<'EOF'
#!/usr/bin/env bash
set -e
B=/opt/reduit; D=$(date +%F_%H%M)
mkdir -p $B/backup/$D
sqlite3 $B/data/db.sqlite3 ".backup '$B/backup/$D/db.sqlite3'"
cp -a $B/data/attachments $B/data/sends $B/data/rsa_key* $B/data/config.json $B/backup/$D/ 2>/dev/null || true
tar -czf $B/backup/reduit_$D.tar.gz -C $B/backup $D && rm -rf $B/backup/$D
find $B/backup -name 'reduit_*.tar.gz' -mtime +30 -delete
EOF
chmod 700 /usr/local/bin/reduit-backup.sh
echo "15 3 * * * root /usr/local/bin/reduit-backup.sh" > /etc/cron.d/reduit-backup

# --- 7. Verifica finale -------------------------------------------------
log "Verifica HTTPS (attendo il certificato)"
for i in $(seq 1 12); do
  if curl -fsS "https://${DOMAIN}/alive" >/dev/null 2>&1; then OK=1; break; fi; sleep 5
done
echo
if [ "${OK:-0}" = 1 ]; then
  echo -e "\033[1;32m✔ Réduit online: https://${DOMAIN}\033[0m"
else
  echo -e "\033[1;33m! HTTPS non ancora pronto: riprova tra poco  curl -I https://${DOMAIN}/alive\033[0m"
fi
echo "Pannello admin: https://${DOMAIN}/admin"
echo "$TOKEN_MSG"
echo
[ "$SIGNUPS" = true ] && echo "Registrazioni APERTE: crea gli account e poi rilancia senza REDUIT_SIGNUPS per chiuderle."
