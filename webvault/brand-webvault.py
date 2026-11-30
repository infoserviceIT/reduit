#!/usr/bin/env python3
"""Réduit - applica nome e logo al sorgente del web vault (vaultwarden/vw_web_builds).

Uso: brand-webvault.py <cartella-vw_web_builds> <cartella-branding>
Richiede: rsvg-convert, ImageMagick (convert)

Ogni sostituzione e' verificata: se upstream cambia un file e il punto di aggancio
sparisce, lo script si ferma con un errore chiaro invece di produrre una build a meta'.
"""
import os
import re
import subprocess
import sys
import tempfile

SRC, BR = (os.path.abspath(a) for a in sys.argv[1:3])
APP = "Réduit"
BLUE_TOP, BLUE_BOTTOM, BLUE_RGB = "#2D4F8F", "#1D386C", "29 56 108"
REPO = "https://github.com/infoserviceIT/reduit"
errors = []


def path(p):
    return os.path.join(SRC, p)


def edit(p, pairs, required=True):
    """Sostituisce testo (str) o regex (tuple ('re', pattern)) in un file."""
    f = path(p)
    s = open(f, encoding="utf-8").read()
    orig = s
    for old, new in pairs:
        if isinstance(old, tuple):
            s2 = re.sub(old[1], new, s, flags=re.S)
        else:
            s2 = s.replace(old, new)
        if s2 == s and required:
            errors.append(f"{p}: aggancio non trovato -> {str(old)[:70]}")
        s = s2
    if s != orig:
        open(f, "w", encoding="utf-8").write(s)


# ---------- glifi SVG (scudo + i) ----------
SHIELD = ('M256 92 L392 140 V250 C392 330 334 386 256 420 C178 386 120 330 120 250 V140 Z '
          'M256 114 L374 155 V250 C374 318 324 367 256 399 C188 367 138 318 138 250 V155 Z')
DOT = '<circle cx="262" cy="196" r="24"/>'
STEM = '<path d="M243 238H281L260 330H222Z"/>'


def icon_group(scale, x=0, y=0, uid="rd"):
    return (f'<g transform="translate({x},{y}) scale({scale})">'
            f'<defs><linearGradient id="{uid}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="{BLUE_TOP}"/><stop offset="1" stop-color="{BLUE_BOTTOM}"/>'
            f'</linearGradient></defs>'
            f'<rect width="512" height="512" rx="104" fill="url(#{uid})"/>'
            f'<path fill="#F2F5FA" fill-rule="evenodd" d="{SHIELD}"/>'
            f'<g fill="#F2F5FA">{DOT}{STEM}</g></g>')


def wordmark(x, y, size, cls):
    return (f'<text x="{x}" y="{y}" class="{cls}" font-family="\'Segoe UI\',\'Helvetica Neue\',Arial,sans-serif" '
            f'font-size="{size}" font-weight="700" letter-spacing="-1">{APP}</text>')


# ---------- 1. Loghi compilati nel codice (libs/assets) ----------
svgdir = "libs/assets/src/svg/svgs/"
logo_ts = ('import { svg } from "../svg";\n\nexport const BitwardenLogo = svg`\n'
           f'<svg version="1.1" viewBox="0 0 290 60" xmlns="http://www.w3.org/2000/svg">\n  <title>{APP}</title>\n'
           f'  {icon_group(60/512, 0, 0, "rdlogo")}\n  {wordmark(74, 46, 46, "tw-fill-marketing-logo")}\n</svg>\n`;\n')
shield_ts = ('import { svg } from "../svg";\n\nconst BitwardenShield = svg`\n'
             f'<svg version="1.1" viewBox="0 0 60 60" xmlns="http://www.w3.org/2000/svg" fill="none">\n<title>{APP}</title>\n'
             f'<g transform="scale({60/512})"><path class="tw-fill-fg-nav" fill-rule="evenodd" d="{SHIELD}"/>'
             f'<g class="tw-fill-fg-nav">{DOT}{STEM}</g></g>\n</svg>\n`;\n\nexport {{ BitwardenShield }};\n')
sidenav_ts = ('import { svg } from "../svg";\n\nconst SideNavLogo = svg`\n'
              '  <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 153 24">'
              f'<g transform="translate(0,-1) scale({26/512})"><path class="tw-fill-fg-nav" fill-rule="evenodd" d="{SHIELD}"/>'
              f'<g class="tw-fill-fg-nav">{DOT}{STEM}</g></g>'
              f'{wordmark(30, 19, 20, "tw-fill-fg-nav")}</svg>\n`;\n\nexport {{ SideNavLogo }};\n')
def product_logo_ts(const, subtitle):
    """Logo della barra laterale (viewBox 800x200): scudo + Réduit + sottotitolo, colore fg-nav."""
    return ('import { svg } from "../svg";\n\n'
            f'const {const} = svg`\n<svg version="1.1" viewBox="0 0 800 200" xmlns="http://www.w3.org/2000/svg">\n'
            f'<title>{APP} {subtitle}</title>\n'
            f'<g transform="translate(0,8) scale({184/512})"><path class="tw-fill-fg-nav" fill-rule="evenodd" d="{SHIELD}"/>'
            f'<g class="tw-fill-fg-nav">{DOT}{STEM}</g></g>\n'
            f'{wordmark(190, 112, 112, "tw-fill-fg-nav")}\n'
            f'<text x="196" y="168" class="tw-fill-fg-nav" font-family="\'Segoe UI\',\'Helvetica Neue\',Arial,sans-serif" '
            f'font-size="46" font-weight="400">{subtitle}</text>\n</svg>\n`;\n\nexport default {const};\n')


for name, content, marker in [("bitwarden-logo.icon.ts", logo_ts, "export const BitwardenLogo"),
                              ("shield.ts", shield_ts, "export { BitwardenShield }"),
                              ("side-nav-logo.ts", sidenav_ts, "export { SideNavLogo }"),
                              ("password-manager.ts", product_logo_ts("PasswordManagerLogo", "Password Manager"),
                               "export default PasswordManagerLogo"),
                              ("admin-console.ts", product_logo_ts("AdminConsoleLogo", "Admin Console"),
                               "export default AdminConsoleLogo")]:
    f = path(svgdir + name)
    if not os.path.exists(f) or marker not in open(f, encoding="utf-8").read():
        errors.append(f"{svgdir}{name}: file o export non trovato")
        continue
    open(f, "w", encoding="utf-8").write(content)

# ---------- 2. Testi ----------
FOOTER_NEW = (f'{APP} · Infoservice — basato su Vaultwarden e sul Bitwarden&reg; Web Vault (GPLv3). '
              f'Non affiliato a Bitwarden Inc. — <a href="{REPO}" target="_blank" rel="noreferrer">sorgenti</a>')
edit("apps/web/src/index.html", [
    ("<title page-title>Vaultwarden Web</title>", f"<title page-title>{APP}</title>"),
    ('alt="Vaultwarden"', f'alt="{APP}"'),
    ('<meta name="theme-color" content="#175DDC" />', f'<meta name="theme-color" content="{BLUE_BOTTOM}" />'),
    ('color="#175DDC"', f'color="{BLUE_BOTTOM}"'),
])
edit("apps/web/src/app/app.component.html", [('alt="Vaultwarden"', f'alt="{APP}"')])
edit("apps/web/src/manifest.json", [('"name": "Vaultwarden Web"', f'"name": "{APP}"'),
                                     ('"theme_color": "#FFFFFF"', f'"theme_color": "{BLUE_BOTTOM}"')])
edit("apps/web/src/app/core/router.service.ts", [('"Vaultwarden Web"', f'"{APP}"')])
edit("apps/web/src/app/auth/settings/two-factor/two-factor-setup-authenticator.component.ts",
     [('"&issuer=Vaultwarden"', f'"&issuer={APP.replace("é", "%C3%A9")}"')])
edit("apps/web/src/app/layouts/header/account-menu.component.html",
     [('href="https://github.com/dani-garcia/vaultwarden"', f'href="{REPO}"')], required=False)
for p in ("apps/web/src/app/layouts/frontend-layout.component.html",
          "libs/components/src/anon-layout/anon-layout.component.html"):
    edit(p, [(">Vaultwarden Web<", f">{APP}<"),
             (("re", r"A modified version of the Bitwarden&reg; Web Vault.*?Bitwarden Inc\."), FOOTER_NEW)])
edit("libs/components/src/tw-theme.css", [
    ("--color-marketing-logo: 15 15 15;", f"--color-marketing-logo: {BLUE_RGB};"),
    # barra laterale: dal grigio scuro Vaultwarden al blu Infoservice (tema chiaro)
    ("--color-background-alt3: 33 37 41;", f"--color-background-alt3: {BLUE_RGB};"),
    ("--color-nav-bg-primary: #212529;", f"--color-nav-bg-primary: {BLUE_BOTTOM};"),
    ("--color-nav-bg-primary-strong: #101215;", "--color-nav-bg-primary-strong: #142850;"),
    # tema scuro: blu notte invece del grigio
    ("--color-nav-bg-primary: var(--color-gray-800);\n  --color-nav-bg-secondary: var(--color-gray-800);",
     "--color-nav-bg-primary: #16294F;\n  --color-nav-bg-secondary: #16294F;"),
    ("--color-nav-bg-primary-strong: var(--color-gray-600);\n  --color-nav-bg-secondary-strong: var(--color-gray-600);",
     "--color-nav-bg-primary-strong: #0E1C38;\n  --color-nav-bg-secondary-strong: #0E1C38;"),
])

# ---------- 3. Immagini ----------
img = path("apps/web/src/images/")
with tempfile.TemporaryDirectory() as t:
    def run(*a):
        subprocess.run(a, check=True)

    def png(svg, w, out, h=None):
        run("rsvg-convert", "-w", str(w), *(["-h", str(h)] if h else []), svg, "-o", out)

    icon, ldark, lwhite = (os.path.join(BR, n) for n in ("icon.svg", "logo-dark.svg", "logo-white.svg"))
    run("cp", ldark, img + "logo.svg")
    run("cp", lwhite, img + "logo-white.svg")
    run("cp", lwhite, img + "register-layout/logo-horizontal-white.svg")
    png(lwhite, 760, img + "register-layout/logo-horizontal-white.png")
    png(ldark, 380, img + "logo-dark@2x.png")
    png(lwhite, 380, img + "logo-white@2x.png")
    run("cp", icon, img + "icon-white.svg")
    png(icon, 256, img + "icon-dark.png")
    png(icon, 256, img + "icon-white.png")
    png(icon, 192, img + "icons/android-chrome-192x192.png")
    png(icon, 512, img + "icons/android-chrome-512x512.png")
    png(icon, 180, img + "icons/apple-touch-icon.png")
    png(icon, 16, img + "icons/favicon-16x16.png")
    png(icon, 32, img + "icons/favicon-32x32.png")
    for s in (16, 32, 48, 64):
        png(icon, s, f"{t}/f{s}.png")
    ico = [f"{t}/f{s}.png" for s in (16, 32, 48, 64)]
    run("convert", *ico, path("apps/web/src/favicon.ico"))
    if os.path.exists(path("libs/components/src/favicon.ico")):
        run("convert", *ico, path("libs/components/src/favicon.ico"))
    pinned = img + "icons/safari-pinned-tab.svg"
    if os.path.exists(pinned):
        run("cp", icon, pinned)

# ---------- 4. Esito ----------
if errors:
    print("ERRORI di branding (upstream cambiato?):", *errors, sep="\n  - ")
    sys.exit(1)
print(f"Branding {APP} applicato a {SRC}")
