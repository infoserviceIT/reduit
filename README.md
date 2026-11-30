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
| `scripts/reduit-install.sh` | Installazione/aggiornamento del server Vaultwarden sulla VPS |

## Aggiornare il web vault

1. Actions → **Réduit web vault** → *Run workflow* con il tag di `vaultwarden/vw_web_builds` (es. `v2026.11.0`)
2. Sulla VPS (root):
   ```bash
   curl -fsSL https://raw.githubusercontent.com/infoserviceIT/reduit/main/scripts/vps-webvault.sh | bash
   ```

## Licenza

GPLv3, come il codice originale da cui deriva. I sorgenti completi si ottengono dai repo upstream
alla versione indicata nella Release, più le modifiche contenute in questo repo.
