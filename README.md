# Réduit

Password manager di **Infoservice** per uso interno e clienti, basato su
[Vaultwarden](https://github.com/dani-garcia/vaultwarden) e sui client open source di Bitwarden (GPLv3).

Server: https://reduit.infoservicelab.it

> Réduit non è affiliato a Bitwarden Inc. né al progetto Vaultwarden.
> "Bitwarden" è un marchio di Bitwarden Inc.; nomi e loghi sono stati sostituiti come richiesto dalle loro linee guida.

## Contenuto del repo

Questo repo **non è un fork**: contiene solo il branding e le build, applicati ai sorgenti ufficiali scaricati a ogni build.

| Percorso | Cosa |
|---|---|
| `branding/` | Icona e loghi Réduit (SVG, stile Infoservice) |
| `webvault/brand-webvault.py` | Applica nome e logo al web vault (`vaultwarden/vw_web_builds`) |
| `.github/workflows/webvault.yml` | Build del web vault → Release `webvault-<versione>-<build>` |
| `scripts/vps-webvault.sh` | Installa/aggiorna il web vault sulla VPS (`ripristina` per tornare all'originale) |
| `scripts/vps-templates.sh` | Brandizza pannello /admin, pagina 404 ed email del server (modelli della stessa versione di Vaultwarden) |
| `scripts/reduit-cliente.py` | Account tecnico: `crea "Cliente" admin@cliente` (organizzazione, raccolte, gruppo tecnici, policy, inviti), `conferma`, `elenco` |
| `scripts/vps-automazione.sh` | Installa reduit-cliente sulla VPS + conferma automatica dei membri ogni 15 minuti |
| `scripts/reduit-install.sh` | Installazione/aggiornamento del server Vaultwarden sulla VPS |
| `branding/brandlib.py` | Funzioni di branding comuni (loghi compilati, colori, utilità immagini) |
| `desktop/brand-desktop.py` | Branding app desktop: nome/logo, server Réduit predefinito, build non firmate, aggiornamenti da `desktop-latest` |
| `.github/workflows/desktop.yml` | Build Windows (NSIS x64) e macOS (DMG universale) → Release `desktop-v<versione>-<build>` e `desktop-latest` |

## Aggiornare il web vault

1. Actions → **Réduit web vault** → *Run workflow* con il tag di `vaultwarden/vw_web_builds` (es. `v2026.11.0`)
2. Sulla VPS (root):
   ```bash
   curl -fsSL https://raw.githubusercontent.com/infoserviceIT/reduit/main/scripts/vps-webvault.sh | bash
   ```

## Aggiornare l'app desktop

Actions → **Réduit desktop** → *Run workflow* con il tag di `bitwarden/clients` (es. `desktop-v2026.11.0`).
Le app installate si aggiornano da sole (Windows) leggendo la Release `desktop-latest`.

## Licenza

GPLv3, come il codice originale da cui deriva. I sorgenti completi si ottengono dai repo upstream
alla versione indicata nella Release, più le modifiche contenute in questo repo.
