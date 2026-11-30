"""Réduit - funzioni di branding comuni a web vault e app desktop (sorgenti bitwarden/clients)."""
import os
import re
import subprocess

APP = "Réduit"
APP_ASCII = "Reduit"
BLUE_TOP, BLUE_BOTTOM, BLUE_RGB = "#2D4F8F", "#1D386C", "29 56 108"
NAV_STRONG, NAV_DARK, NAV_DARK_STRONG = "#142850", "#16294F", "#0E1C38"
REPO = "https://github.com/infoserviceIT/reduit"
SERVER = "https://reduit.infoservicelab.it"
FONT = "'Segoe UI','Helvetica Neue',Arial,sans-serif"

# glifo: scudo (il "ridotto") + "i" Infoservice come serratura, su griglia 512x512
SHIELD = ('M256 92 L392 140 V250 C392 330 334 386 256 420 C178 386 120 330 120 250 V140 Z '
          'M256 114 L374 155 V250 C374 318 324 367 256 399 C188 367 138 318 138 250 V155 Z')
DOT = '<circle cx="262" cy="196" r="24"/>'
STEM = '<path d="M243 238H281L260 330H222Z"/>'


class Brander:
    def __init__(self, src, branding_dir):
        self.src = os.path.abspath(src)
        self.br = os.path.abspath(branding_dir)
        self.errors = []

    # ---------- utilità ----------
    def path(self, p):
        return os.path.join(self.src, p)

    def read(self, p):
        return open(self.path(p), encoding="utf-8").read()

    def write(self, p, s):
        open(self.path(p), "w", encoding="utf-8").write(s)

    def edit(self, p, pairs, required=True):
        """pairs: (vecchio, nuovo) testo, oppure (("re", pattern), nuovo) regex, oppure
        (("nth", pattern, n), nuovo) per sostituire solo l'n-esima occorrenza (1-based) della regex."""
        if not os.path.exists(self.path(p)):
            if required:
                self.errors.append(f"{p}: file non trovato")
            return
        s = orig = self.read(p)
        for old, new in pairs:
            if isinstance(old, tuple) and old[0] == "re":
                s2 = re.sub(old[1], new, s, flags=re.S)
            elif isinstance(old, tuple) and old[0] == "nth":
                ms = list(re.finditer(old[1], s))
                s2 = s if len(ms) < old[2] else s[:ms[old[2] - 1].start()] + new + s[ms[old[2] - 1].end():]
            else:
                s2 = s.replace(old, new)
            if s2 == s and required:
                self.errors.append(f"{p}: aggancio non trovato -> {str(old)[:80]}")
            s = s2
        if s != orig:
            self.write(p, s)

    def run(self, *a):
        subprocess.run(a, check=True)

    def png(self, svg, w, out, h=None, bg=None):
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        self.run("rsvg-convert", "-w", str(w), *(["-h", str(h)] if h else []),
                 *(["-b", bg] if bg else []), svg, "-o", out)

    def ico(self, out, sizes=(16, 24, 32, 48, 64, 128, 256), svg=None):
        svg = svg or self.icon
        tmp = []
        for s in sizes:
            t = f"/tmp/_ico_{s}.png"
            self.png(svg, s, t)
            tmp.append(t)
        self.run("convert", *tmp, out)

    @property
    def icon(self):
        return os.path.join(self.br, "icon.svg")

    def finish(self):
        if self.errors:
            print("ERRORI di branding (upstream cambiato?):", *self.errors, sep="\n  - ")
            raise SystemExit(1)

    # ---------- SVG ----------
    @staticmethod
    def icon_group(scale, x=0, y=0, uid="rd"):
        return (f'<g transform="translate({x},{y}) scale({scale})">'
                f'<defs><linearGradient id="{uid}" x1="0" y1="0" x2="0" y2="1">'
                f'<stop offset="0" stop-color="{BLUE_TOP}"/><stop offset="1" stop-color="{BLUE_BOTTOM}"/>'
                f'</linearGradient></defs>'
                f'<rect width="512" height="512" rx="104" fill="url(#{uid})"/>'
                f'<path fill="#F2F5FA" fill-rule="evenodd" d="{SHIELD}"/>'
                f'<g fill="#F2F5FA">{DOT}{STEM}</g></g>')

    @staticmethod
    def glyph(scale, cls=None, fill=None, x=0, y=0):
        a = f'class="{cls}"' if cls else f'fill="{fill}"'
        return (f'<g transform="translate({x},{y}) scale({scale})"><path {a} fill-rule="evenodd" d="{SHIELD}"/>'
                f'<g {a}>{DOT}{STEM}</g></g>')

    @staticmethod
    def wordmark(x, y, size, cls=None, fill=None, weight=700, text=APP):
        a = f'class="{cls}"' if cls else f'fill="{fill}"'
        return (f'<text x="{x}" y="{y}" {a} font-family="{FONT}" '
                f'font-size="{size}" font-weight="{weight}" letter-spacing="-1">{text}</text>')

    # ---------- loghi compilati in libs/assets ----------
    def assets_svgs(self):
        d = "libs/assets/src/svg/svgs/"
        logo_ts = ('import { svg } from "../svg";\n\nexport const BitwardenLogo = svg`\n'
                   f'<svg version="1.1" viewBox="0 0 290 60" xmlns="http://www.w3.org/2000/svg">\n  <title>{APP}</title>\n'
                   f'  {self.icon_group(60/512, 0, 0, "rdlogo")}\n  {self.wordmark(74, 46, 46, "tw-fill-marketing-logo")}\n</svg>\n`;\n')
        shield_ts = ('import { svg } from "../svg";\n\nconst BitwardenShield = svg`\n'
                     f'<svg version="1.1" viewBox="0 0 60 60" xmlns="http://www.w3.org/2000/svg" fill="none">\n<title>{APP}</title>\n'
                     f'{self.glyph(60/512, "tw-fill-fg-nav")}\n</svg>\n`;\n\nexport {{ BitwardenShield }};\n')
        sidenav_ts = ('import { svg } from "../svg";\n\nconst SideNavLogo = svg`\n'
                      '  <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 153 24">'
                      f'{self.glyph(26/512, "tw-fill-fg-nav", y=-1)}{self.wordmark(30, 19, 20, "tw-fill-fg-nav")}</svg>\n`;\n\n'
                      'export { SideNavLogo };\n')

        def product(const, subtitle):
            return ('import { svg } from "../svg";\n\n'
                    f'const {const} = svg`\n<svg version="1.1" viewBox="0 0 800 200" xmlns="http://www.w3.org/2000/svg">\n'
                    f'<title>{APP} {subtitle}</title>\n{self.glyph(184/512, "tw-fill-fg-nav", y=8)}\n'
                    f'{self.wordmark(190, 112, 112, "tw-fill-fg-nav")}\n'
                    f'{self.wordmark(196, 168, 46, "tw-fill-fg-nav", weight=400, text=subtitle)}\n</svg>\n`;\n\n'
                    f'export default {const};\n')

        for name, content, marker in [
                ("bitwarden-logo.icon.ts", logo_ts, "export const BitwardenLogo"),
                ("shield.ts", shield_ts, "export { BitwardenShield }"),
                ("side-nav-logo.ts", sidenav_ts, "export { SideNavLogo }"),
                ("password-manager.ts", product("PasswordManagerLogo", "Password Manager"), "export default PasswordManagerLogo"),
                ("admin-console.ts", product("AdminConsoleLogo", "Admin Console"), "export default AdminConsoleLogo")]:
            f = self.path(d + name)
            if not os.path.exists(f) or marker not in open(f, encoding="utf-8").read():
                self.errors.append(f"{d}{name}: file o export non trovato")
                continue
            self.write(d + name, content)

    # ---------- colori (tema Tailwind condiviso) ----------
    def theme_colors(self):
        p = "libs/components/src/tw-theme.css"
        self.edit(p, [
            (("nth", r"--color-marketing-logo: [^;]+;", 1), f"--color-marketing-logo: {BLUE_RGB};"),
            (("nth", r"--color-background-alt3: [^;]+;", 1), f"--color-background-alt3: {BLUE_RGB};"),
            # tema chiaro (1a occorrenza) e scuro (2a occorrenza) della barra laterale
            (("nth", r"--color-nav-bg-primary: [^;]+;", 2), f"--color-nav-bg-primary: {NAV_DARK};"),
            (("nth", r"--color-nav-bg-primary-strong: [^;]+;", 2), f"--color-nav-bg-primary-strong: {NAV_DARK_STRONG};"),
            (("nth", r"--color-nav-bg-primary: [^;]+;", 1), f"--color-nav-bg-primary: {BLUE_BOTTOM};"),
            (("nth", r"--color-nav-bg-primary-strong: [^;]+;", 1), f"--color-nav-bg-primary-strong: {NAV_STRONG};"),
        ])
