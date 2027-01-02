# homelab

Personal home server stack running on `cartman` (192.168.1.20).

Forked from [sebgl/htpc-download-box](https://github.com/sebgl/htpc-download-box).

## Stack

| Service | Hostname | Port | Purpose |
|---|---|---|---|
| traefik | traefik.home.kurup.net | 80/443 | Reverse proxy + TLS |
| homepage | home.kurup.net | 3000 | Service dashboard |
| jellyfin | jellyfin.home.kurup.net | 8096 | Media server |
| sonarr | sonarr.home.kurup.net | 8989 | TV show monitoring and downloads |
| radarr | radarr.home.kurup.net | 7878 | Movie monitoring and downloads |
| prowlarr | prowlarr.home.kurup.net | 9696 | Indexer manager |
| bazarr | bazarr.home.kurup.net | 6767 | Subtitle downloader |
| deluge | deluge.home.kurup.net | 8112 | Torrent downloader (via VPN) |
| sabnzbd | sabnzbd.home.kurup.net | 8080 | Usenet downloader (via VPN) |
| calibre-web | books.home.kurup.net | 8083 | Ebook library UI + OPDS catalog |
| uptime-kuma | uptime.home.kurup.net | 3001 | Service uptime monitoring |
| scrutiny | scrutiny.home.kurup.net | 8085 | Disk SMART health monitoring |
| netdata | netdata.home.kurup.net | 19999 | System metrics (CPU, memory, disk, network) |
| gluetun | — | — | VPN gateway (PureVPN via OpenVPN) |
| grampsweb | grampsweb.home.kurup.net | 5000 | Genealogy app |
| assistant | — | — (internal) | Phone check-ins to the private life repo (WS31) |
| readeck | readeck.home.kurup.net | 8000 | Read-later archive (WS16) |
| seerr | requests.home.kurup.net | 5055 | Media requests (WS9; formerly Jellyseerr) |
| sparkyfitness | fitness.home.kurup.net | 3004 | Nutrition and meal tracking (WS33) |

Deluge and SABnzbd run behind the VPN (`network_mode: service:gluetun`); their ports are published on the gluetun container. Most other services use host networking, with Traefik providing the `*.home.kurup.net` hostnames and TLS (LAN + Tailscale only).

### Not in the compose stack

- **Home Assistant** — runs on a separate Raspberry Pi (HAOS), not on cartman. This repo only holds its Traefik route, Homepage tile, and the runbook: [docs/runbooks/home-assistant.md](docs/runbooks/home-assistant.md) (`ha.home.kurup.net`).

## Docs

- [docs/runbooks/](docs/runbooks/) — operational runbooks (access, backups, recovery)
- [docs/ws7-book-acquisition.md](docs/ws7-book-acquisition.md) — Shelfmark vs LazyLibrarian evaluation (WS7)
- [ROADMAP.md](ROADMAP.md) — planned work

## Setup

```bash
cp .env.example .env
# fill in .env values
docker compose up -d
```

## First-run service configuration

Some settings live inside each service's config volume (`$CONFIG_ROOT/<service>/`), which is **not** in this repo and survives across deploys. After a fresh setup you must set these by hand:

- **Deluge download location.** Set both *Download to* and *Move completed to* to `/data/torrents` in the web UI (Preferences → Downloads). The image defaults to `/downloads`, which isn't mounted — downloads will connect to peers but stall at 0% because Deluge can't write the files. `/data/torrents` matches what Sonarr/Radarr see, so completed imports work without remote-path mapping. (Don't work around this by mounting `/downloads` instead — it breaks that path consistency.)
- **VPN P2P location.** `SERVER_COUNTRIES` in `compose.yml` must be a location your VPN provider permits P2P on, or torrents announce fine but never connect to peers.
- **Sabnzbd behind Traefik (5.2+), including Tailscale.** Sabnzbd 5.2 rejects requests carrying an `X-Forwarded-For` header by default, so `https://sabnzbd.home.kurup.net` returns `403 External internet access denied` through Traefik even though direct `:8080` returns 200. Set `verify_xff_header = 1` and `xff_trusted_hosts = 172.18.0.0/16` in `sabnzbd.ini` (or Settings → General) so Traefik's docker bridge is trusted to supply the client IP. Also, Tailscale clients (`100.64.0.0/10`) are not in Sabnzbd's built-in `LAN_RANGES`: to allow Tailscale and LAN clients to reach the web UI, set `local_ranges = 192.168.0.0/16, 172.16.0.0/12, 10.0.0.0/8, 100.64.0.0/10` (setting `local_ranges` replaces the default LAN list, so keep the private ranges in it). Login and API-key auth are unaffected by all of these. If editing `sabnzbd.ini` by hand, run `docker stop sabnzbd` first, edit, then `docker start sabnzbd` — otherwise shutdown overwrites the file.
- **Readeck (WS16).** The first visit to `https://readeck.home.kurup.net` shows the onboarding page to create the admin account. Everything is in `${CONFIG_ROOT}/readeck`; no separate database.
- **Seerr (WS9, formerly Jellyseerr).** The first visit to `https://requests.home.kurup.net/setup` requires signing in with a **Jellyfin admin** account (Jellyfin URL `http://192.168.1.20:8096`); it then creates its own Jellyfin API key. Connect Radarr (`http://192.168.1.20:7878`) and Sonarr (`http://192.168.1.20:8989`) in Settings. Its database and logs are in `${CONFIG_ROOT}/seerr`; the directory must be writable by uid 1000 (`node` in the container).
- **SparkyFitness (WS33).** Open `https://fitness.home.kurup.net` and create the first account; that account becomes admin and can add others. The API, server, uploads and Postgres data are in `${CONFIG_ROOT}/sparkyfitness`. The four app secrets are in the homelab `.env` on cartman (see `.env.example`); changing `BETTER_AUTH_SECRET` logs everyone out and locks out 2FA users, and changing `SPARKY_FITNESS_API_ENCRYPTION_KEY` makes stored provider credentials unreadable.
- **Scrutiny email alerts (WS23).** The SMTP settings live in `${CONFIG_ROOT}/scrutiny/scrutiny.yaml` (mode 0600, on cartman only) and use the same Amazon SES sender as root's msmtp. The file is not in git because it contains the SES password. Scrutiny logs its notify URL at INFO, so `log.level` is set to `WARN` to keep the password out of the container log. Test with `curl -X POST http://localhost:8085/api/health/notify`.

### Seeding & automatic cleanup

Goal: after a download finishes, Radarr/Sonarr import it (hardlink into `/data/media`, so it costs no extra disk), the torrent keeps seeding to a target ratio, then gets removed automatically — leaving the library copy for Jellyfin. Set it up once:

1. **Radarr & Sonarr** → Settings → Download Clients → enable **Remove Completed Downloads**. This removes a torrent from Deluge (and deletes its data) once it's imported *and* finished seeding. (Radarr's Deluge integration does not expose seed-ratio fields, so the ratio is set in Deluge — next step.)
2. **Deluge** → Preferences → Queue → check **Share Ratio Reached**, set the ratio (e.g. `2.0`), and choose **Pause torrent** (not *Remove torrent*). Deluge pauses the torrent at the ratio; Radarr/Sonarr then do the actual removal, keeping their records in sync. Letting Deluge remove it instead orphans files and desyncs the *arr history.

Notes:
- Because `/data/torrents` and `/data/media` share the `/data` mount, imports are **hardlinks** — the same bytes appear in both places (link count `2`) and seeding uses no extra space. Removing the torrent just drops the extra link; Jellyfin's copy is untouched.
- **Private trackers** often require a minimum seed *time* (e.g. 72h) on top of ratio, which Deluge's ratio rule doesn't enforce — keep that in mind so you don't get penalised for removing too early.

## Deploy (from laptop)

```bash
make deploy
```

Pushes the latest committed changes to cartman and restarts affected containers. Requires SSH access to `cartman` and the repo cloned at `~/dev/homelab` on the server.

> **Note:** `.env` is never touched by deploy — manage it manually on cartman.

## Environment Variables

See `.env.example` for all required variables, including:
- `CF_DNS_API_TOKEN` — Cloudflare API token for Traefik TLS certs (create at Cloudflare → My Profile → API Tokens → Edit zone DNS, scoped to `kurup.net`)
- `HOMEPAGE_VAR_*` — API keys for service dashboard widgets

## Ebook Library

Calibre-Web reads from `$MEDIA_ROOT/media/books/`. If you have an existing Calibre library, locate it first:

```bash
find /mnt /home -name "metadata.db" 2>/dev/null
```

Then move it to `$MEDIA_ROOT/media/books/` before starting the `calibre-web` container. On first run, point the setup wizard at `/books/library` (or whichever subdirectory your library is in).
