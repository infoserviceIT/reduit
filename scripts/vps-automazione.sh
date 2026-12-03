#!/usr/bin/env bash
# Réduit - installa lo strumento reduit-cliente e la conferma automatica dei membri (ogni 15 minuti).
# Uso (root):  bash vps-automazione.sh
set -euo pipefail
REF="${REDUIT_REF:-main}"
CONF=/root/.reduit-automazione
die(){ echo -e "\033[1;31mERRORE: $*\033[0m"; exit 1; }
[ "$(id -u)" -eq 0 ] || die "esegui come root"

python3 -c "import cryptography" 2>/dev/null || { apt-get update -qq && apt-get install -y -qq python3-cryptography >/dev/null; }
curl -fsSL "https://raw.githubusercontent.com/infoserviceIT/reduit/$REF/scripts/reduit-cliente.py" -o /usr/local/bin/reduit-cliente
chmod 700 /usr/local/bin/reduit-cliente
echo "✔ installato /usr/local/bin/reduit-cliente"

if [ ! -f "$CONF" ]; then
  cat > "$CONF" <<'EOF'
# Réduit - credenziali dell'account tecnico (solo root)
REDUIT_URL=https://reduit.infoservicelab.it
BW_EMAIL=automazione@infoservicelab.it
BW_CLIENTID=INSERISCI_client_id
BW_CLIENTSECRET=INSERISCI_client_secret
BW_PASSWORD=INSERISCI_master_password
REDUIT_OWNER_EMAIL=federico.copeta@gmail.com
EOF
  chmod 600 "$CONF"
  echo "➜ creato $CONF: completalo con  nano $CONF"
fi

cat > /etc/cron.d/reduit-conferma <<'EOF'
# Réduit: conferma automatica dei membri che hanno accettato l'invito
*/15 * * * * root /usr/local/bin/reduit-cliente conferma >> /var/log/reduit-cliente.log 2>&1
EOF
echo "✔ conferma automatica ogni 15 minuti (log: /var/log/reduit-cliente.log)"
