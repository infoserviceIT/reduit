#!/usr/bin/env bash
# Réduit - brandizza pannello /admin, pagina 404 ed email del server Vaultwarden.
# Scarica i modelli originali della STESSA versione del server in uso, sostituisce nome/logo/colori
# e li installa in /opt/reduit/data/templates (cartella che Vaultwarden legge al posto dei modelli interni).
# Uso (root):  bash vps-templates.sh            -> installa/aggiorna
#              bash vps-templates.sh ripristina -> rimuove i modelli Réduit (torna agli originali)
set -euo pipefail
BASE=/opt/reduit; DEST="$BASE/data/templates"; DOMAIN="${REDUIT_DOMAIN:-reduit.infoservicelab.it}"
REF="${REDUIT_REF:-main}"   # versione del repo infoserviceIT/reduit da cui prendere la traduzione
die(){ echo -e "\033[1;31mERRORE: $*\033[0m"; exit 1; }
[ "$(id -u)" -eq 0 ] || die "esegui come root"

if [ "${1:-}" = "ripristina" ]; then
  rm -rf "$DEST"; docker restart reduit >/dev/null; echo "Modelli originali Vaultwarden ripristinati."; exit 0
fi

VER="$(docker exec reduit /vaultwarden --version 2>/dev/null | head -1 | awk '{print $2}')"
[[ "$VER" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "versione del server non rilevata ($VER)"
echo "==> Server Vaultwarden $VER"

TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
curl -fsSL "https://codeload.github.com/dani-garcia/vaultwarden/tar.gz/refs/tags/$VER" \
  | tar -xz -C "$TMP" --wildcards "*/src/static/templates/*"
SRC="$(echo "$TMP"/*/src/static/templates)"
[ -f "$SRC/admin/base.hbs" ] || die "modelli non trovati nel sorgente $VER"
rm -rf "$SRC/scss"          # i fogli di stile restano quelli interni (legati alla versione del web vault)
curl -fsSL "https://raw.githubusercontent.com/infoserviceIT/reduit/$REF/scripts/templates_it.py" -o "$TMP/templates_it.py"

python3 - "$SRC" "$DOMAIN" "$TMP" <<'PY'
import os, re, sys
src, domain, tmp = sys.argv[1:4]
sys.path.insert(0, tmp)
from templates_it import translate

# --- traduzione italiana delle email (prima del branding) ---
tot = 0
for f in sorted(os.listdir(os.path.join(src, "email"))):
    p = os.path.join(src, "email", f)
    s, k = translate(open(p, encoding="utf-8").read())
    tot += k
    open(p, "w", encoding="utf-8").write(s)
print(f"Email tradotte in italiano ({tot} frasi)")
APP, BLUE = "Réduit", "#1D386C"
errors = []

def edit(rel, pairs):
    p = os.path.join(src, rel)
    s = open(p, encoding="utf-8").read()
    for old, new in pairs:
        if old.startswith("re:"):
            s2 = re.sub(old[3:], new, s, flags=re.S)
        else:
            s2 = s.replace(old, new)
        if s2 == s:
            errors.append(f"{rel}: aggancio non trovato -> {old[:60]}")
        s = s2
    open(p, "w", encoding="utf-8").write(s)

# --- pannello admin ---
edit("admin/base.hbs", [
    ('href="{{urlpath}}/vw_static/vaultwarden-favicon.png"', 'href="{{urlpath}}/images/icons/favicon-32x32.png"'),
    ("<title>Vaultwarden Admin Panel</title>", f"<title>{APP} Admin</title>"),
    ('navbar-dark bg-dark mb-4 shadow fixed-top"', f'navbar-dark mb-4 shadow fixed-top" style="background-color:{BLUE}"'),
    ('<img class="vaultwarden-icon" src="{{urlpath}}/vw_static/vaultwarden-icon.png" alt="V">aultwarden Admin',
     f'<img src="{{{{urlpath}}}}/images/icon-white.svg" alt="" width="32" height="32" class="me-2">{APP} Admin'),
])
# --- email: intestazione con logo Réduit, piè di pagina Infoservice ---
edit("email/email_header.hbs", [
    ("<title>Vaultwarden</title>", f"<title>{APP}</title>"),
    ('<img src="{{img_src}}logo-gray.png" alt="Vaultwarden" width="190" height="39"',
     f'<img src="https://{domain}/images/logo-dark@2x.png" alt="{APP}" width="190" height="50"'),
])
edit("email/email_footer.hbs", [
    ('href="https://github.com/dani-garcia/vaultwarden"', 'href="https://infoservicelab.it"'),
    (r're:<img src="\{\{img_src\}\}mail-github\.png"[^>]*/>', f"{APP} &middot; Infoservice"),
])
edit("email/email_footer_text.hbs", [
    ("Github: https://github.com/dani-garcia/vaultwarden", f"{APP} - Infoservice - https://infoservicelab.it"),
])
edit("404.hbs", [("Vaultwarden (unofficial Bitwarden&reg; server)", f"{APP} &middot; Infoservice")])

# --- tutti i testi: Vaultwarden -> Réduit (non nei link, non nel forum di supporto) ---
n = 0
for root, _, files in os.walk(src):
    for f in files:
        p = os.path.join(root, f)
        s = open(p, encoding="utf-8").read()
        s2 = re.sub(r"Vaultwarden(?! Forum)", APP, s)
        if s2 != s:
            n += 1
            open(p, "w", encoding="utf-8").write(s2)

if errors:
    print("ERRORI (modelli upstream cambiati?):", *errors, sep="\n  - "); sys.exit(1)
print(f"Modelli brandizzati ({n} file con testo sostituito)")
PY

rm -rf "$DEST.new"; cp -r "$SRC" "$DEST.new"
echo "$VER" > "$DEST.new/.reduit-version"
rm -rf "$DEST"; mv "$DEST.new" "$DEST"
docker restart reduit >/dev/null
sleep 4
curl -fsS http://127.0.0.1:8090/alive >/dev/null && echo -e "\033[1;32m✔ Pannello admin ed email Réduit attivi (modelli Vaultwarden $VER)\033[0m"
