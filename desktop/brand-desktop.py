#!/usr/bin/env python3
"""Réduit - applica nome, logo, server predefinito e configurazione di build all'app desktop
(sorgente bitwarden/clients, variante GPL/OSS).

Uso: brand-desktop.py <cartella-bitwarden-clients> <cartella-branding>
Richiede: rsvg-convert, ImageMagick (convert), pip install icnsutil

Scelte:
- appId proprio (it.infoservicelab.reduit) e dati utente separati da Bitwarden ufficiale
- ID native messaging com.8bit.bitwarden INVARIATO: l'estensione browser ufficiale dialoga con Réduit
- regione predefinita = server Réduit (l'utente non deve digitare l'URL)
- build non firmate: Windows NSIS senza signtool, macOS firma ad-hoc senza notarizzazione
  e senza estensioni autofill/Safari (richiedono certificati Apple)
- aggiornamenti automatici dalle Release GitHub "desktop-latest" di infoserviceIT/reduit
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "branding"))
from brandlib import APP, APP_ASCII, BLUE_BOTTOM, REPO, SERVER, Brander  # noqa: E402

APP_ID = "it.infoservicelab.reduit"
UPDATE_URL = f"{REPO}/releases/download/desktop-latest"
D = "apps/desktop/"

b = Brander(*sys.argv[1:3])

# ---------- 1. loghi e colori dell'interfaccia (condivisi col web vault) ----------
b.assets_svgs()
b.theme_colors()

# ---------- 2. server predefinito: la regione "US" diventa Réduit, le altre spariscono ----------
REGION = f'''export const PRODUCTION_REGIONS: RegionConfig[] = [
  {{
    key: Region.US,
    domain: "{SERVER.replace("https://", "")}",
    urls: {{
      base: null,
      api: "{SERVER}/api",
      identity: "{SERVER}/identity",
      icons: "{SERVER}/icons",
      webVault: "{SERVER}",
      notifications: "{SERVER}/notifications",
      events: "{SERVER}/events",
      scim: null,
      send: "{SERVER}",
    }},
  }},
];
'''
b.edit("libs/common/src/platform/services/default-environment.service.ts",
       [(("re", r"export const PRODUCTION_REGIONS: RegionConfig\[\] = \[\n.*?\n\];\n"), REGION)])

# ---------- 3. electron-builder.json ----------
cfg_path = b.path(D + "electron-builder.json")
cfg = json.load(open(cfg_path, encoding="utf-8"))
cfg["extraMetadata"] = {"name": APP_ASCII.lower()}
cfg["productName"] = APP
cfg["appId"] = APP_ID
cfg["copyright"] = "Copyright © 2015-2026 Bitwarden Inc. — Réduit © Infoservice di Federico Copeta (GPLv3)"
cfg["publish"] = {"provider": "generic", "url": UPDATE_URL}
for k in ("appxManifestCreated",):
    cfg.pop(k, None)
# Windows: installer NSIS classico, non firmato
w = cfg["win"]
w["target"] = ["nsis"]
w.pop("signtoolOptions", None)
w.pop("signExts", None)
w["artifactName"] = f"{APP_ASCII}-Setup-${{version}}.${{ext}}"
cfg["nsis"] = dict(cfg.get("nsisWeb", {}))
cfg["nsis"].update({"artifactName": f"{APP_ASCII}-Setup-${{version}}.${{ext}}",
                    "deleteAppDataOnUninstall": False, "createDesktopShortcut": True,
                    "shortcutName": APP})
for k in ("nsisWeb", "appx", "portable"):
    cfg.pop(k, None)
# macOS: firma ad-hoc, niente provisioning/notarizzazione/runtime rafforzato
m = cfg["mac"]
for k in ("provisioningProfile", "entitlements", "entitlementsInherit"):
    m.pop(k, None)
m["identity"] = "-"
m["hardenedRuntime"] = False
m["target"] = ["dmg", "zip"]
m["artifactName"] = f"{APP_ASCII}-${{version}}-${{arch}}.${{ext}}"
m.get("extendInfo", {}).pop("BitwardenAppGroupIdentifier", None)
m["signIgnore"] = [s for s in m.get("signIgnore", []) if "appex" not in s]
cfg["dmg"]["artifactName"] = f"{APP_ASCII}-${{version}}.${{ext}}"
cfg.pop("mas", None)
json.dump(cfg, open(cfg_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

# ---------- 4. script di pacchettizzazione (after-pack): niente estensioni Apple, firma ad-hoc ----------
b.edit(D + "scripts/after-pack.js", [
    ('"com.bitwarden.desktop": "entitlements.desktop_proxy.plist",',
     f'"com.bitwarden.desktop": "entitlements.desktop_proxy.plist",\n  "{APP_ID}": "entitlements.mac.inherit.plist",'),
    ("      copyMacOsAutofillExtension(context);\n      copySafariExtension(context);",
     "      // Réduit: estensioni autofill/Safari omesse (richiedono firma Apple)"),
    (("re", r'if \(process\.env\.GITHUB_ACTIONS === "true"\) \{\n\s+if \(is_mas\) \{.*?\n\s+\} else \{\n\s+id = "Developer ID Application: Bitwarden Inc";\n\s+\}'),
     'if (process.env.GITHUB_ACTIONS === "true") {\n      id = "-"; // Réduit: firma ad-hoc'),
    ("-f --timestamp --options runtime", '-f ${id === "-" ? "" : "--timestamp"} --options runtime'),
])

# ---------- 5. testi: "Bitwarden" -> "Réduit" dove indica l'app (non estensione/azienda) ----------
KEEP = re.compile(r"browser|estensione|extension|Inc\b|bitwarden\.com|Authenticator|Secrets Manager|Bitwarden Send", re.I)
n = 0
for f in glob.glob(b.path(D + "src/locales/*/messages.json")):
    data = json.load(open(f, encoding="utf-8"))
    for v in data.values():
        msg = v.get("message")
        if isinstance(msg, str) and "Bitwarden" in msg and not KEEP.search(msg):
            v["message"] = msg.replace("Bitwarden", APP)
            n += 1
    json.dump(data, open(f, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
if n < 50:
    b.errors.append(f"locales: solo {n} testi sostituiti (struttura cambiata?)")
b.edit(D + "package.json", [('"author": "Bitwarden Inc. <hello@bitwarden.com> (https://bitwarden.com)"',
                             '"author": "Infoservice <info@infoservicelab.it> (https://infoservicelab.it)"'),
                            ('"homepage": "https://bitwarden.com"', f'"homepage": "{REPO}"')])
b.edit(D + "resources/windows_plugin_authenticator_config.stable.json", [('"name": "Bitwarden"', f'"name": "{APP}"')])

# ---------- 6. icone e immagini ----------
res, img = b.path(D + "resources/"), b.path(D + "src/images/")
b.png(b.icon, 1024, res + "icon.png")
b.ico(res + "icon.ico")
for s in (16, 32, 64, 128, 256, 512, 1024):
    b.png(b.icon, s, f"/tmp/_icns_{s}.png")
b.run(sys.executable, "-m", "icnsutil", "compose", "-f", res + "icon.icns",
      *[f"/tmp/_icns_{s}.png" for s in (16, 32, 128, 256, 512, 1024)])
b.run("cp", res + "icon.icns", res + "dmg.icns")
for f in glob.glob(res + "windows_plugin_authenticator_logo_*.stable.svg"):
    b.run("cp", b.icon, f)
b.png(b.icon, 256, img + "icon.png")
b.ico(img + "icon.ico")
# icone barra di sistema macOS: "template" nera (macOS la adatta al tema) ed evidenziata bianca
glyph_svg = lambda col: ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="80 80 352 352">'
                         f'{Brander.glyph(1, fill=col)}</svg>')
for name, col in (("icon-template", "#000000"), ("icon-highlight", "#FFFFFF")):
    open(f"/tmp/{name}.svg", "w").write(glyph_svg(col))
    b.png(f"/tmp/{name}.svg", 16, img + f"{name}.png")
    b.png(f"/tmp/{name}.svg", 32, img + f"{name}@2x.png")
# barra laterale installer Windows (164x314, BMP) e sfondo DMG
side = (f'<svg xmlns="http://www.w3.org/2000/svg" width="164" height="314"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="#2D4F8F"/><stop offset="1" stop-color="{BLUE_BOTTOM}"/></linearGradient></defs>'
        f'<rect width="164" height="314" fill="url(#g)"/>{Brander.glyph(0.22, fill="#F2F5FA", x=26, y=40)}'
        f'{Brander.wordmark(82, 196, 30, fill="#FFFFFF").replace("<text ", "<text text-anchor=\"middle\" ")}'
        f'{Brander.wordmark(82, 222, 12, fill="#C9D5EA", weight=400, text="Infoservice").replace("<text ", "<text text-anchor=\"middle\" ")}</svg>')
open("/tmp/side.svg", "w").write(side)
b.png("/tmp/side.svg", 164, "/tmp/side.png", 314)
b.run("convert", "/tmp/side.png", "-alpha", "off", "-type", "TrueColor", "BMP3:" + res + "installerSidebar.bmp")
dmg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="540" height="380"><rect width="540" height="380" fill="#F2F5FA"/>'
       f'{Brander.wordmark(270, 70, 30, fill=BLUE_BOTTOM, text="Installa " + APP).replace("<text ", "<text text-anchor=\"middle\" ")}'
       f'<path d="M232 185h70l-14-12M302 185l-14 12" stroke="{BLUE_BOTTOM}" stroke-width="5" fill="none" stroke-linecap="round"/>'
       f'{Brander.wordmark(270, 330, 14, fill="#5A6B8C", weight=400, text="Trascina l’icona nella cartella Applicazioni").replace("<text ", "<text text-anchor=\"middle\" ")}</svg>')
open("/tmp/dmg.svg", "w").write(dmg)
b.png("/tmp/dmg.svg", 540, res + "background.png", 380)
b.png("/tmp/dmg.svg", 1080, res + "background@2x.png", 760)

b.finish()
print(f"Branding {APP} applicato all'app desktop in {b.src} ({n} testi)")
