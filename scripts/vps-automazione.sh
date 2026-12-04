#!/usr/bin/env bash
# Réduit - installa lo strumento reduit-cliente e la passata automatica ogni 15 minuti
# (conferma dei membri; con REDUIT_SEGRETO impostato anche la sincronizzazione col portale).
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

if ! grep -q '^PORTALE_PONTE=' "$CONF"; then
  cat >> "$CONF" <<'EOF'
# ponte col portale (uguali a REDUIT_SEGRETO e REDUIT_TRASPORTO del file dei segreti del portale)
PORTALE_PONTE=https://www.infoservicelab.it/reduit-ponte.asp
REDUIT_SEGRETO=
REDUIT_TRASPORTO=
EOF
  echo "➜ aggiunte a $CONF le voci del ponte col portale (vuote: sincronizzazione spenta)"
fi

# passata ogni 15 minuti: con REDUIT_SEGRETO impostato sincronizza col portale (e conferma i membri),
# altrimenti solo conferma dei membri che hanno accettato l'invito
rm -f /etc/cron.d/reduit-conferma
cat > /usr/local/bin/reduit-passata <<EOF
#!/bin/sh
if grep -Eq '^REDUIT_SEGRETO=.{32,}' $CONF; then
  exec /usr/local/bin/reduit-cliente sincronizza
else
  exec /usr/local/bin/reduit-cliente conferma
fi
EOF
chmod 700 /usr/local/bin/reduit-passata
cat > /etc/cron.d/reduit-cliente <<'EOF'
# Réduit: passata automatica (vedi /usr/local/bin/reduit-passata)
*/15 * * * * root /usr/local/bin/reduit-passata >> /var/log/reduit-cliente.log 2>&1
EOF
echo "✔ passata automatica ogni 15 minuti (log: /var/log/reduit-cliente.log)"
