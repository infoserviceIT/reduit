#!/usr/bin/env python3
"""Réduit - applica nome e logo al sorgente del web vault (vaultwarden/vw_web_builds).

Uso: brand-webvault.py <cartella-vw_web_builds> <cartella-branding>
Richiede: rsvg-convert, ImageMagick (convert)
Ogni sostituzione e' verificata: se upstream cambia, lo script si ferma con un errore chiaro.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "branding"))
from brandlib import APP, BLUE_BOTTOM, REPO, Brander  # noqa: E402

b = Brander(*sys.argv[1:3])

# 1. loghi compilati e colori
b.assets_svgs()
b.theme_colors()

# 2. testi
FOOTER_NEW = (f'{APP} · Infoservice — basato su Vaultwarden e sul Bitwarden&reg; Web Vault (GPLv3). '
              f'Non affiliato a Bitwarden Inc. — <a href="{REPO}" target="_blank" rel="noreferrer">sorgenti</a>')
b.edit("apps/web/src/index.html", [
    ("<title page-title>Vaultwarden Web</title>", f"<title page-title>{APP}</title>"),
    ('alt="Vaultwarden"', f'alt="{APP}"'),
    ('<meta name="theme-color" content="#175DDC" />', f'<meta name="theme-color" content="{BLUE_BOTTOM}" />'),
    ('color="#175DDC"', f'color="{BLUE_BOTTOM}"'),
])
b.edit("apps/web/src/app/app.component.html", [('alt="Vaultwarden"', f'alt="{APP}"')])
b.edit("apps/web/src/manifest.json", [('"name": "Vaultwarden Web"', f'"name": "{APP}"'),
                                       ('"theme_color": "#FFFFFF"', f'"theme_color": "{BLUE_BOTTOM}"')])
b.edit("apps/web/src/app/core/router.service.ts", [('"Vaultwarden Web"', f'"{APP}"')])
b.edit("apps/web/src/app/auth/settings/two-factor/two-factor-setup-authenticator.component.ts",
       [('"&issuer=Vaultwarden"', '"&issuer=R%C3%A9duit"')])
b.edit("apps/web/src/app/layouts/header/account-menu.component.html",
       [('href="https://github.com/dani-garcia/vaultwarden"', f'href="{REPO}"')], required=False)
for p in ("apps/web/src/app/layouts/frontend-layout.component.html",
          "libs/components/src/anon-layout/anon-layout.component.html"):
    b.edit(p, [(">Vaultwarden Web<", f">{APP}<"),
               (("re", r"A modified version of the Bitwarden&reg; Web Vault.*?Bitwarden Inc\."), FOOTER_NEW)])

# 2b. traduzioni: "Bitwarden" -> "Réduit" + dialogo di benvenuto
b.locales("apps/web/src/locales/*/messages.json", overrides={
    "it": {"vaultWelcomeDialogTitle": f"Sei dentro! Benvenuto in {APP}",
           "vaultWelcomeDialogDescription": f"Conserva tutte le tue password e le informazioni personali nella cassaforte {APP}. Ti mostriamo come funziona.",
           # riquadro "Get started with your vault" (non tradotto upstream)
           "getStartedWithYourVault": "Inizia a usare la tua cassaforte",
           "onboardingChecklistSubtitle": f"Completa questi passaggi per proteggere i tuoi dati e sfruttare al meglio {APP}",
           "onboardingCreateYourAccountTitle": "Crea il tuo account",
           "onboardingImportYourPasswordsTitle": "Importa le tue password",
           "onboardingImportDataSubtitle": "Risparmia tempo importando i dati da un altro gestore di password. Puoi anche aggiungere le voci a mano.",
           "onboardingImportCta": "Importa password",
           "onboardingInstallTheBrowserExtensionTitle": "Installa l'estensione del browser",
           "onboardingInstallExtensionSubtitle": "Fissa l'estensione nel browser: entrerai più in fretta e salverai le password senza fatica.",
           "onboardingInstallExtensionCta": "Installa l'estensione",
           "onboardingTasksComplete": "$COMPLETED$ di $TOTAL$ completati",
           "dismissThisChecklist": "Nascondi questo elenco",
           "completed": "Completato"},
})
# scudo Bitwarden nel riquadro "Inizia a usare la tua cassaforte" -> scudo generico
b.edit("apps/web/src/app/vault/individual-vault/vault-onboarding/vault-onboarding.component.html",
       [('startIcon="bwi-bitwarden-shield"', 'startIcon="bwi-shield"')])

# 3. immagini
img = b.path("apps/web/src/images/")
ldark, lwhite = (os.path.join(b.br, n) for n in ("logo-dark.svg", "logo-white.svg"))
b.run("cp", ldark, img + "logo.svg")
b.run("cp", lwhite, img + "logo-white.svg")
b.run("cp", lwhite, img + "register-layout/logo-horizontal-white.svg")
b.png(lwhite, 760, img + "register-layout/logo-horizontal-white.png")
b.png(ldark, 380, img + "logo-dark@2x.png")
b.png(lwhite, 380, img + "logo-white@2x.png")
b.run("cp", b.icon, img + "icon-white.svg")
b.banner_png(img + "welcome-dialog-graphic.png", 2440, 904)
b.png(b.icon, 256, img + "icon-dark.png")
b.png(b.icon, 256, img + "icon-white.png")
for size, name in ((192, "android-chrome-192x192"), (512, "android-chrome-512x512"), (180, "apple-touch-icon"),
                   (16, "favicon-16x16"), (32, "favicon-32x32")):
    b.png(b.icon, size, img + f"icons/{name}.png")
b.ico(b.path("apps/web/src/favicon.ico"), (16, 32, 48, 64))
if os.path.exists(b.path("libs/components/src/favicon.ico")):
    b.ico(b.path("libs/components/src/favicon.ico"), (16, 32, 48, 64))
if os.path.exists(img + "icons/safari-pinned-tab.svg"):
    b.run("cp", b.icon, img + "icons/safari-pinned-tab.svg")

b.finish()
print(f"Branding {APP} applicato al web vault in {b.src}")
