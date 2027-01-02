# Roadmap

Home server stack on `cartman` (192.168.1.20). Finished workstreams move to
[ROADMAP-done.md](ROADMAP-done.md) (WS1-4, 8, 10, 11, 25, 30); numbers are never reused.

**Order (decided 2026-11-08, a few hours a week):** first protection: WS23, WS17, WS5.
Then WS14. The rest after, one project at a time; the small ones (WS9, WS12, WS16) fit
between big ones. What matters most to keep: home video, then photos, then `~/Sync`.

---

## WS5: Backup

duplicacy (homebook) backs up cartman, brookfield and Home Assistant hourly to wdmybook4tb
and daily to B2. See homebook `docs/runbooks/duplicacy-backup.md`.

- [x] **Fix the mpuri001 Gmail backup** (2026-11-25). It had failed with "Invalid credentials"
      since 2021-12-14. New app password (needed 2-Step Verification turned on) in the vault as
      `SECRET_IMAP_GMAIL_PASSWORD_MALA`; first full sync done (38G); the nightly cron job and
      its healthchecks.io ping now cover both accounts

---

## WS6: Claude Code Sandbox

Run Claude Code where it can't affect the host beyond intended limits.

- [ ] Decide what to isolate (files, network, commands) and where (cartman, brookfield)
- [ ] Pick one: Docker container, VM, bubblewrap/firejail, or Claude Code's own permissions

---

## WS7: Automated Book Acquisition

Replace Readarr for ebook downloads (currently uploaded by hand in Calibre-Web).

- [x] Evaluate [Shelfmark](https://github.com/calibrain/shelfmark) and
      [LazyLibrarian](https://gitlab.com/LazyLibrarian/LazyLibrarian): recommendation is
      Shelfmark (Lite image), see [docs/ws7-book-acquisition.md](docs/ws7-book-acquisition.md)
- [ ] Pick the winner (recommendation: Shelfmark)
- [ ] Add the winner to compose.yml, wired to SABnzbd and the Calibre library
- [ ] Verify new books appear in Calibre-Web
- [ ] Metadata on upload (Google Books needs an API key; Goodreads' API is gone)

---

## WS9: Media Requests (Jellyseerr)

Let the family request movies and shows without Radarr/Sonarr access.

- [x] Deploy Seerr (the project renamed from Jellyseerr) v3.5.2 in compose.yml; Traefik route
      `requests.home.kurup.net` and Homepage tile
- [ ] First sign-in with a Jellyfin admin account (the Jellyfin admin password is not in the
      vault), then connect Radarr and Sonarr
- [ ] Invite the family; test a request end to end

---

## WS12: Swap Deluge → qBittorrent

Torrents are only a fallback to SABnzbd, so do a clean swap, not a migration. qBittorrent
has native *arr seed limits and ratio **and** seed-time limits (no AutoRemovePlus).

Gotchas: Web UI on **8112** (Deluge's port; SABnzbd owns 8080 on gluetun). Runs as
`network_mode: service:gluetun`. Mount `${MEDIA_ROOT}/torrents:/data/torrents` so imports
hardlink. First start sets a random password: see `docker logs qbittorrent`.

- [ ] Note private-tracker torrents still seeding in Deluge (e.g. `auctor.tv`)
- [ ] compose.yml: replace `deluge` with `lscr.io/linuxserver/qbittorrent` (`WEBUI_PORT=8112`)
- [ ] Rename the Traefik router (`config/traefik/dynamic/services.yml`) and Homepage tile
- [ ] Set a real password; save path `/data/torrents`; categories `radarr`, `sonarr`; ratio
      2.0 or 14 days seeding → Pause
- [ ] Radarr/Sonarr: swap the download client (`127.0.0.1:8112`), set seed limits
- [ ] Re-add the private-tracker torrents and Force Recheck
- [ ] Test grab → import (hardlink) → seed → cleanup; update README and CLAUDE.md
- [ ] Delete `${CONFIG_ROOT}/deluge` after a few days (until then it's the rollback)

---

## WS13: Family Ebook Library

Make Calibre-Web usable by all five of us. Every device is a Kindle or the Kindle app, so
Send-to-Kindle email is the delivery path.

- [ ] Send-to-Kindle email in Calibre-Web, through Forward Email (already paid for, and a
      dedicated sender keeps the Gmail and SES credentials out of Calibre-Web)
  - [ ] Create an alias such as `books@kuruptraining.com` and generate its password
  - [ ] Calibre-Web: `smtp.forwardemail.net`, port 465, SSL/TLS, login = the full alias address
  - [ ] Approve that sender in each Amazon account
  - [ ] Test with a large illustrated EPUB (Forward Email's attachment limit not confirmed)
- [ ] An account per person, each with their Kindle address
- [ ] The college kid's devices on the tailnet; test from off the LAN
- [ ] A short "how to get a book" note for the family

---

## WS14: Photos — Replace Google Photos (Immich)

Make cartman the primary home for family photos, then leave Google Photos. **Before
starting, run `/grill-me` on this plan.**

The library is `~/Pictures` (413G, dataset `vkstoragepool/Pictures`, Shotwell, viewed over
waypipe: `docs/runbooks/shotwell.md`). Neither it nor the Shotwell library
(`~/.local/share/shotwell`) is backed up: Google Photos is the only other copy.

Decided: Immich, importing into Immich-managed storage on the pool with `immich-go`; the
Immich app replaces Syncthing for phone photos; shared links for people without accounts;
pin the version. **Google stays on until a B2 restore is verified.**

- [x] Backup first: snapshots and duplicacy → B2 for the photo data (with WS17). Pictures and
      the Shotwell library: snapshots since 2026-11-21, in B2 since 2026-11-23
- [ ] Immich stack in compose.yml (server, ML, Postgres with vectors, Redis), `/dev/dri`
- [ ] Traefik route (`photos.home.kurup.net`) and Homepage tile
- [ ] Five accounts; partner sharing / family albums
- [ ] Import `~/Pictures` (optionally merge a Takeout for albums); check counts and dates
- [ ] Immich app with auto-backup on all five phones, over the tailnet
- [ ] Test-restore the photos from B2
- [ ] Retire the camera folders in Syncthing, `~/Sync/Vinod/Photos-inbox` (upload to Immich
      instead) and the Shotwell workflow; then downgrade Google

---

## WS15: Home Assistant Buildout

Design and live state: [docs/runbooks/home-assistant.md](docs/runbooks/home-assistant.md).
Constraints: as local as possible, and everything still works physically if HA is down.

- [ ] **Foundation:** all five as Persons, Companion app on every phone (presence)
- [ ] **Security:** Reolink person/vehicle/package alerts to phones; Zigbee door and motion
      sensors, gated on away mode
- [ ] **Smart plugs** on lamps, keeping physical control
- [ ] **Local voice** last (Voice PE or Whisper/Piper)
- [ ] Check the hardware: Zigbee/Z-Wave stick model, the unboxed smart plugs; assign the
      kitchen devices

---

## WS16: Read-Later Archive (Readeck)

Save articles from phones, archived in full on cartman. Single binary on SQLite.

- [x] Add `readeck` v0.23.6 to compose.yml, data in `${CONFIG_ROOT}/readeck`
- [x] Traefik route `readeck.home.kurup.net` and Homepage tile
- [ ] Create account(s) and save from phones over the tailnet

---

## WS17: Storage Plan for the Rebuilt Pool

Make protection deliberate. Classes: **irreplaceable** (snapshots + duplicacy → B2),
**re-downloadable** (nothing), **scratch** (nothing). Decided: home video and photos go to B2
through duplicacy (about +$7/month). Google Takeout is itself the local copy: no backup. wdmybook4tb
(local duplicacy storage, ~7.5 years powered on) is replaced when it fails, not before.

| Dataset | What | Snapshots | duplicacy → B2 |
|---|---|---|---|
| `config` | service state | yes | yes |
| `data` | media | no | only `media/homevideos` |
| `Pictures` | photos, 413G | yes | yes (since 2026-11-21) |
| `Music` | 29G | yes | yes |
| `home-backup` | `~/backup`, 63G | yes | yes |
| `archive` | google-takeout (1.1T) | no (decided 2026-11-24) | **no** |

- [x] Confirm the classes. `~/backup` goes to B2: `gmail` (58G) is the offlineimap mirror,
      `backup-acorn` (5.9G) is the only copy; ~$0.40/month
- [x] Snapshots for irreplaceable datasets (Pictures, Music, home-backup since 2026-11-21;
      not `archive`: it stays the Takeout dump, see WS18)
- [x] duplicacy for `archive/movies`, Pictures and the Shotwell library (about 1.2T more in B2).
      Runs are flock'd. Phase 1, Pictures + Shotwell, is done: the first B2 copy finished by
      2026-11-23 (B2 cartman rev 49965 holds 146k Pictures files, 466G; it held the lock, so the
      11-22 copy was skipped and the 11-23 one catches up). Phase 2: WS18 moved
      `archive/movies` into `data/media/homevideos/imported/` (2026-11-24), already in the
      duplicacy filter; B2 holds it since 2026-11-26 (WS18's B2 item)
- [x] Check `duplicacy2` on wdmybook3tb holds nothing unique, then let it go (2026-11-26).
      Unencrypted, 3 revisions from Aug 2025 (`cartman-home` r1-2, `homevideos` r1). Matched by
      file hash against cartman rev 50080: `homevideos` all present; `cartman-home` 535G, 3.4G
      not. That was 11 July 2025 phone photos and 3 webcam videos (restored to `~/Pictures` and
      `~/Videos/Webcam`, kept), ~42k gmail messages since deleted (vvkurup `bak.*`,
      mpuri001: let go), old `dev/` file versions and dotfiles
- [x] Verify the rescue copies (2026-11-26). Every `movies` and `vpkurup-recovery` file on
      wdmybook3tb has a same-size pool copy (10,359 + 1,040 by name too; 372 under another name,
      the WS18 dedupe); the first 168 `cmp`'d identical, then both dirs were deleted from the
      disk. Its 2023-04-28 Takeout (14 zips, 700G) isn't on the pool: not kept, the 2026-11-07
      export replaces it
- [x] Retire wdmybook3tb (2026-11-27). Nothing on it was kept (`duplicacy2`, 2023 Takeout).
      Out of homebook's `usb_disks`, unmounted, out of fstab. One zero pass over the whole disk
      (22 h, ended at "No space left on device"); pending sectors 2,164 → 0 with 0 reallocated,
      so they took the zeros too; first 1G and last 64M read back as zeros. Unplugged; goes to
      the county shredder with the old pool drives
- [x] Delete the empty `backup` dataset (2026-11-22)
- [x] Sort through `archive/vpkurup-recovery` (2026-11-24): all kept, moved out, source deleted (WS18)
- [ ] Renew the Takeout schedule by Nov 2027 (a quarterly reminder mail runs)

---

## WS18: Home Videos

Consolidate `media/homevideos` (88G, backed up) and `archive/movies` (694G, not backed up),
which probably overlap.

Inventory (2026-11-22):
- `homevideos`: 598 files, mostly avi. Year folders, `yt`, `reviewed`, and `NCYTE` (68G:
  the kids' NC Youth Tap Ensemble shows). Holds a stray `.duplicacy/` from when it was its own
  repo; drop it when consolidating.
- `archive/movies`: 10,821 files, mostly mp4. `new` (670G), `raw` (32G), `complete` (1G).
- Duplicates (`jdupes -r`, report in `~/ws18-dupes.txt` on cartman): 376 files in 327 sets,
  37G. Only 42 sets span both; the rest are copies within `archive/movies`. The two barely
  overlap, so consolidating is a move, not a dedupe.

- [x] Inventory both and find duplicates
- [x] Layout: `vkstoragepool/data/homevideos`, its own dataset (snapshots on) mounted at
      `data/media/homevideos`, so Jellyfin and the duplicacy filter are unchanged (2026-11-22)
- [x] Delete `/mnt/storage/data/media/homevideos.old` (the pre-dataset copy) after a clean
      duplicacy run (2026-11-22)
- [x] Move `archive/movies` into `homevideos/imported/` (2026-11-24). rsync copy, then
      `rsync -n --checksum` found no differences (10,821 files, 755,964,174,396 bytes both
      sides); in local duplicacy from rev 50017; source deleted, `archive` 1.74T → 1.05T
- [x] Confirm B2 holds a cartman revision with all of `imported/` (2026-11-26). B2 cartman
      rev 50031 (11-24 20:50) lists 10,821 files and 755,964,174,396 bytes under `imported/`,
      the rsync-verified totals; `duplicacy check -storage b2 -r 50031`: all chunks exist
      (B2 total 1368G in 309,278 chunks)
- [x] Drop the duplicates (2026-11-24): `jdupes -r` found 327 sets, 703 files. Kept the copy
      outside `imported/` when there was one, else the earliest name; `cmp`-verified all 376
      pairs, then deleted the extras (36.7G, freed as `homevideos` snapshots expire). Plan and
      script in `~/ws18-dedupe-plan.txt` and `~/ws18-dedupe.sh` on cartman
- [x] Drop the stray `homevideos/.duplicacy/`: already gone. It didn't come across in the
      2026-11-22 move to the new dataset and isn't in its oldest snapshot
- [x] Don't snapshot `archive` (decided 2026-11-24). Each quarterly Takeout export could pin
      the previous 1.1T for up to 12 months, and 2.85T free fits two or three. `archive` stays
      the Takeout dump with snapshots off
- [x] Move `vpkurup-recovery` out (2026-11-24). One Windows profile (`C:\Users\vpkurup`), 34G,
      1,040 files, none of it elsewhere. Kept all: personal recordings (Captures, 2008 Movies,
      Home Movie-2, Voice Memos; 36 files) → `homevideos/vpkurup/`; Vedanta lectures, devotional
      audio, iTunes books and lecture DVD/VCD rips (1,004 files) → `~/Music/vpkurup/`. Both have
      snapshots + duplicacy. Checksum-verified (38,388,454,788 bytes both sides), source deleted;
      script in `~/vpk-move.sh` on cartman

---

## WS19: Review How Syncthing Is Used

Folders: Vinod's Dropbox (`~/Sync/Vinod`) and one camera folder per family member. Nothing in
`~/Sync` is backed up or versioned, yet cartman's cron jobs depend on `~/Sync/Vinod`.

- [ ] Decide what each folder is for and who should have it
- [ ] Camera folders: retire once Immich (WS14) replaces them
- [ ] Protect what stays: duplicacy for `~/Sync/Vinod` and/or file versioning on cartman
- [ ] Remove retired devices (giannis, kenny); decide about drkurup.com (do1); Kavi's
      phone hasn't connected for months
- [ ] Bring do1's Syncthing image up to date (my-servers `images/compose.yml`). It's pinned to
      `linuxserver/syncthing:v1.12.1-ls43` (Jan 2021); current is 2.1.7. Dependabot only
      proposes tags with the same `-ls43` suffix, so it creeps forward one 2021 patch at a time.
      Jump the pin by hand (v1 → v2 is a major upgrade; check the migration notes), or drop
      do1 from Syncthing if the drkurup.com decision above retires it
- [ ] Use `~/Sync/Shared` or drop it from the playbook

---

## WS20: Bring Back the 99-Day Signal

`~/dev/ninety-nine` mails a daily buy/sell signal from SPY's 99-day highs. It's Python 2 with
Alpha Vantage, and its cron job is disabled.

- [x] Pick a free daily SPY price source: Yahoo Finance chart API (no key; Stooq now needs JS)
- [x] Port to Python 3 with uv; drop the pickle and recompute from 2016-07-01 each run
- [x] Re-enable the cartman cron (04:45) that mails the signal
- [x] Drop `alpha_vantage_api_key` from the vault and `~/.cron-secrets.env`

---

## WS21: Camera Video Sweep Without Ruby

`video-mv` (`~/Sync/Vinod/bin`) moves videos out of the camera folders before a Shotwell
import, renamed `YYYY-MM-DD-HH-MM-SS-<person>-<file>`. It replaced `video-mv.rb` (cartman
has no Ruby).

- [x] Remove the `~/movies` symlink (it points at the failing wdmybook3tb)
- [x] Rewrite in bash or stdlib Python: same naming, all folders, dry-run mode; destination
      `archive/movies/new` until WS18 decides. Now `video-mv` (stdlib Python, names by mtime).
      Since WS18 it moves to `data/media/homevideos/imported/new` (2026-11-29)
- [ ] Retire it when Immich (WS14) replaces the camera folders

---

## WS22: Review the Python Tooling

pyenv + pyenv-virtualenv and direnv's `layout pyenv` (all 14 `.envrc` in `~/dev`) date from
years ago; asdf overlaps; the Mac moved to mise. It broke on 2026-11-08 when a Mac dotfiles
change dropped pyenv from `.bash_profile`.

- [ ] Choose: uv (versions, venvs, lockfiles, `uv tool install`) and/or mise (replaces pyenv
      and asdf, as on the Mac)
- [ ] Pick the matching direnv pattern; migrate the `.envrc` files, homebook first
- [ ] Update homebook's vinod role and the dotfiles to match on Linux and macOS
- [ ] Remove unused Python versions
- [ ] cartman needs neither pyenv nor asdf. It has no Python projects (just the old
      3.7.0/3.9.0 and virtualenvs copied from the Hitachi), and ansible runs from brookfield.
      So keep the pyenv install and its -dev build libraries to laptops, or replace them with
      uv on both (checked 2026-11-22: 13 of 14 `.envrc` still use `layout pyenv`; only
      my-servers uses uv)

---

## WS23: Catch Silent Failures

Most scheduled jobs fail silently: HA backups failed from June to Nov 2026, mpuri001 since
2021, and a stalled B2 copy went unnoticed. Alerts go by email.

- [x] A healthchecks.io check per scheduled job on cartman that nothing else watches; ping
      on success, so a failure, a missed run or a hang alerts. Free tier: 20 checks. Pattern
      and list: homebook `docs/runbooks/duplicacy-backup.md` ("healthchecks.io pings")
  - [x] duplicacy hourly backup, `duplicacy check`, B2 copy, HA pull (the staleness check
        can't see a failed pull: the backup after it succeeds on stale files)
  - [x] pinboard (now verifies the download; an API error used to overwrite the backup)
  - [x] offlineimap, both accounts (mpuri001 joined 2026-11-25 after WS5's new app password)
  - Skipped on purpose: both prunes (no data lost when one fails) and the HA duplicacy
    backup (the staleness check covers it)
- [x] brookfield stays on the staleness check, with a grace period that survives a vacation.
      Done as: stale = online on the tailnet 24h+ after its last backup, plus a 14-day
      backstop (homebook `files/duplicacy-staleness-check`)
- [x] Scrutiny alerts by email (SMART changes on the pool and USB disks). Done 2027-01-01:
      `${CONFIG_ROOT}/scrutiny/scrutiny.yaml` uses Amazon SES via Shoutrrr, tested with
      `/api/health/notify`; `log.level: WARN` keeps the URL and its password out of logs
- [x] Monthly `ansible-playbook --check` on cartman (no `--diff`), reporting to healthchecks,
      so playbook drift shows up within a month; brookfield gets a manual run after upgrades.
      Done as homebook `bin/drift-check`, run by hand from brookfield: a timer can't reach
      cartman without a passphrase-less sudo-capable key, so the check (30 days + 7 grace)
      is the reminder. Check mode now reports changed=0 when nothing has drifted

---

## WS24: Pick the Best Photos for Shutterfly

A separate pass after the regular sweep (`docs/runbooks/shotwell.md`, "Processing new
photos"): review the library, pick the best photos, and upload them to Shutterfly, today
from monthly albums in Shotwell exported over waypipe.

- [ ] Write down the current flow as it is (how picks are marked, album per month or per
      book, export settings, upload from brookfield's browser) in the Shotwell runbook
- [ ] Decide where it lives once WS14 lands: Shotwell albums now vs. Immich albums or
      favorites later, so the effort isn't spent twice
- [ ] Make the export-to-brookfield step one command (or an Immich download)
- [ ] Pick a cadence (monthly?) and add it to the processing runbook

---

## WS26: Backup Storage Trends

The daily duplicacy jobs went quiet in WS25 (`cron-quiet`; output only on failure). Their
reports were also how storage size got checked now and then. Today that means reading
`/var/log/duplicacy-check.log` on cartman, which holds only the latest run and no history.

- [x] Decide what to track: per-client snapshot size and unique chunk bytes (from
      `duplicacy check -stats`), the storage's total size and free space on wdmybook4tb, and
      B2 bucket size (from the weekly B2 check log)
- [x] Record it daily: `backup-storage-trends` (root cron 06:45) writes `trends.csv` and
      `clients.csv` under `/mnt/storage/config/backup-storage` (in config snapshots + B2)
- [x] Look at it: `backup-storage-summary` mails a monthly summary on the 1st (07:05)
- [x] Optional: alert on a jump (>25% and >50 GiB day over day) or free space below 10%

---

## WS27: Fix my-servers CI Staging SSH

my-servers CI rehearses every push to `main` on a throwaway droplet (`bin/staging-up`). About
half the runs fail before Ansible starts: the new droplet answers `Permission denied
(publickey)` for CI's freshly generated key, for the full 3-minute wait (Nov 19, and twice on
Nov 23 for the syncthing merge). Runs in between passed with the same image and size.

- [x] Confirm the cause (2026-11-23): `staging-up` built `--ssh-keys` from
      `doctl compute ssh-key list` moments after CI imported its key, and that list lagged the
      import, so the droplet never got CI's key. The first run with logging showed it directly
- [x] Fix (my-servers PR #15, 2026-11-23): CI passes its key ID as `STAGING_SSH_KEY_ID` and
      `staging-up` adds it if missing; key IDs are logged; the SSH wait is 10 minutes. First run
      after merge: SSH in 23s, converged
- [x] Delete the leaked DO key `my-servers-ci-44658951986` (Nov 20 run; deleted 2026-11-23)

---

## WS28: Merge homebook into homelab

homebook (Ansible OS config for cartman, brookfield and the laptop) and homelab (the services
on cartman) cover the same machines, and their runbooks point at each other all the time. The
Shotwell setup is in one and its runbook in the other. Make one repo for home infrastructure.
my-servers (the cloud box) stays separate. `~/dev/CLAUDE.md` is the stopgap until this lands.

- [ ] Decide the direction and the name: homebook into homelab (homelab has the ROADMAP and more
      day-to-day use) or both into a new repo
- [ ] Decide the layout, e.g. `ansible/` (playbook, roles, inventory, vault) next to
      `compose.yml`, with one `docs/runbooks/`
- [ ] Merge with history (`git subtree add` or `git filter-repo` into a subdirectory)
- [ ] Fix everything that knows homebook's path: `ansible.cfg`, `.vault_pass`, `.envrc`/direnv,
      `bin/drift-check` and its cron job and healthchecks.io check, GitHub CI, links between runbooks
- [ ] Combine CLAUDE.md and README; move the Claude memory notes
      (`~/.claude/projects/-home-vinod-dev-homebook/memory/`) to the merged repo's project
- [ ] Archive the homebook GitHub repo with a README pointing to the new place
- [ ] Update `~/dev/CLAUDE.md`

---

## WS29: Private Repo for Personal and Health Records

Personal and health information has no home. Keep it away from the infrastructure repos:
those hold code, logs and cron output, get worked on by Claude often, and some are on GitHub.

- [ ] Decide what goes in: health (conditions, medications, visits, labs, vaccinations), family
      documents (IDs, passports and renewal dates, insurance, accounts list), household records
- [ ] Decide whether home-inventory folds in as `household/` (the same "records about our life"
      shape) or stays separate
- [ ] Decide where it's hosted and how it's protected: local only plus encrypted backup, private
      GitHub, and whether sensitive files are encrypted at rest (git-crypt, age, sops)
- [ ] Make sure it's in the duplicacy backup (homebook `files/duplicacy-filters`)
- [ ] Write the repo's CLAUDE.md: what Claude may read, never echoing identifiers (insurance or
      ID numbers) into terminal output or outside services
- [ ] Update `~/dev/CLAUDE.md`

---

## WS31: Personal Assistant (life digest + house digest)

Decided 2026-12-06. A small assistant on cartman to support two personal goals (the goals,
targets and personal details are in the private `~/dev/life/PLAN.md`, not here: this repo is
public). Review at the end of February, then decide whether an agent framework (Hermes,
OpenClaw, nanoMuse) is worth it.

**Design**
- **Data:** private repo `~/dev/life` (first step of WS29). Main copy on cartman (always on),
  working copy on brookfield, never on GitHub, in duplicacy. Its CLAUDE.md limits what
  Claude reads.
- **Check-ins:** ntfy both ways, two unguessable topics, tailnet only. A listener appends
  messages to `inbox/YYYY-MM.md` and commits; short prefixes are parsed by scripts.
  Signal (signal-cli) if typing in the ntfy app gets old.
- **Life digest (weekly), writing prompt and appointment summaries:** scripts + templates.
  Personal and health data may go to a hosted model only under the data policy below.
- **House digest:** weekly + daily alert only on change. Sources: home-inventory, ROADMAP +
  git history, Scrutiny / Uptime Kuma / healthchecks / drift-check. Scripts extract facts,
  never raw logs, `.env` or crontab. No `my-finances` for now.
- **Models:** a hosted model (Claude API) for writing suggestions, ranking house facts, and
  personal-data analysis that meets the data policy below. No agent framework until the review.
- **Data policy (revised 2026-12-31):** "personal and health data never goes to a model" was
  never enforceable -- LLMs are already used over `my-finances` and the dev repos. A hosted
  model may see personal data only when **all** of these hold: the provider retains nothing and
  does not train on the data (zero-data-retention; verified account-wide 2026-12-31). US-only
  in-region routing needs a Business/Enterprise plan, so it is not enabled; the data
  is scoped to a single directory; the agent has no shell access and no access to secrets
  (vault password, keys, `.env`); untrusted web/email content is never ingested in the same
  session as personal data (that combination is a prompt-injection exfiltration path); and raw
  identifiers are summarized before they leave the machine. Health identifiers stay local.
  The operational version lives in `life/CLAUDE.md` ("What may go to a model").
- **Code:** `homelab/assistant/`, one `assistant` compose service (listener + in-container
  scheduler), internal network, no ports, no route. Mounts: `life/` rw, `home-inventory/`
  and `homelab/` ro; service health via APIs, no docker socket. API key and ntfy topics in
  `.env`.

**Build, each stage usable on its own:**
- [x] 1. `life` repo + duplicacy, ntfy topics, listener -> `inbox/` (2026-12-06)
- [x] 2. Life digest, appointment summary, writing prompt: templated, no model (2026-12-06).
      Formats in `assistant/checkins.py`; text `digest`, `summary` or `prompt` for one now
- [x] 3. House digest + change alerts (2026-12-06). Hourly checks; Uptime Kuma and
      healthchecks.io need API keys in `.env`. Text `house` for one now
- [ ] 4. Writing suggestions via hosted model
- [ ] End-of-February review

**Background: local-model exploration (2026-12-05).** Inspired by Craig Andera's OpenClaw
post. No machine here has a real GPU, so local models were tried on cartman and removed:
- [x] Run Ollama + Open WebUI on cartman (2026-12-05): **too slow, removed.** All 8 cores
      pinned while generating. Measured (tokens/s, write / read):
      - qwen3:8b: 5-6 / 13. Thinking on: ~1 min for a two-sentence answer; off: ~10 s
      - qwen3:4b: 9 / 26-29, but this tag always thinks (ignores think=false), so short
        answers took ~50 s; one page of notes in, three bullets out: 2 min 20 s
      - Quality: summarised notes correctly but embellished; restating, not insight
      Usable for occasional short questions only; not for an assistant reading my data and
      reasoning over several steps. Setup is in git (commit 37d8e6f) if it's ever wanted again.
- [x] One-off test of qwen3:30b-a3b (MoE, ~3B active) on cartman, 2026-12-05: 18GB RAM,
      ~10 tok/s on short prompts, 5-6 with a page of input, reads ~20 tok/s; always thinks.
      Task: 19 inventory items, "what's overdue, which warranties end within 6 months".
      Avoided both traps (expired Pixel 9a, Yoga outside window) but each of two runs missed
      one real item (Pixel 10a warranty; fridge service). 2-7 min per answer. Smarter than
      8B, still unreliable and slow here. Firebat (Ryzen 7735HS, 16GB, dual-channel, 680M)
      would be ~2x faster but needs 32GB+ RAM for this model.

---

## WS32: Hardware Watchdog on cartman

On 2026-12-25 at 06:52 unattended-upgrades upgraded glibc. systemd reloaded itself
(`Reexecuting`), and the box froze: power on, no ARP reply, and the journal stops at that line.
The dead-man switch (WS23) alerted at 07:20, but cartman stayed down until a hard reset on
12/30, five days later. The upgrade had finished (`dpkg --audit` clean). A hardware watchdog
would have rebooted it within minutes. No ARP reply means the kernel itself hung, not just
systemd: the cause is unknown (a one-off driver or firmware hang, or hardware).

- [x] Find which watchdog the board has: Intel PCH `iTCO_wdt` (TCO version 6, TCOBASE 0x0400);
      loaded at boot via `/etc/modules-load.d/iTCO_wdt.conf` with homebook tag `watchdog`
- [ ] Check that it is enabled in the BIOS (not verified remotely; the module found it)
- [x] Have systemd feed it: `/etc/systemd/system.conf.d/99-watchdog.conf` sets
      `RuntimeWatchdogSec=1min` and `RebootWatchdogSec=1min`; reloaded and verified
      `state=active`, `timeout=60`
- [x] Turn lockups into recorded panics: `/etc/sysctl.d/99-watchdog.conf` sets
      `kernel.softlockup_panic=1`, `kernel.hardlockup_panic=1`, `kernel.panic=10`
- [ ] Test it on purpose (`echo c > /proc/sysrq-trigger` crashes the kernel; reboots cartman)
      and confirm cartman comes back, the containers restart by themselves, and a record
      lands in `/var/lib/systemd/pstore`
- [ ] If it freezes again, suspect hardware first: memtest86+ overnight, then the power supply
      and temperatures
- [x] Note in homebook `docs/runbooks/dead-mans-switch.md`: a reboot from the watchdog
      shows up as a short gap in the pings, and `journalctl --list-boots` shows it afterwards

---

## WS33: SparkyFitness (Nutrition Tracking)

Self-hosted, privacy-first nutrition and food tracker: meals, calories, macros, food
databases and water. Exercise, body measurements, sleep, cycle and meds are secondary.
Source-available (non-commercial licence), fine for personal use. Mobile apps for iOS and
Android sync with Apple Health / Android Health Connect. AI features are optional and
BYOK. Current release: v1.14.1 (2026-12-25).

Stack: `sparkyfitness-db` (postgres:18.3-alpine), `sparkyfitness-server` (API, port 3010)
and `sparkyfitness-frontend` (nginx, port 3004). State under
`${CONFIG_ROOT}/sparkyfitness`, so the `config` dataset snapshots and duplicacy cover it.

- [ ] Decide who uses it (Vinod only or family) and whether to enable the AI features
- [x] compose.yml: three services pinned to v1.14.1 (Postgres, server, nginx frontend), state
      under `${CONFIG_ROOT}/sparkyfitness`; generated `SPARKY_FITNESS_DB_PASSWORD`,
      `SPARKY_FITNESS_APP_DB_PASSWORD`, `SPARKY_FITNESS_API_ENCRYPTION_KEY` and
      `BETTER_AUTH_SECRET` in the cartman `.env`; set `TZ` and the frontend URL
      `https://fitness.home.kurup.net`; `SPARKY_FITNESS_TRUSTED_PROXY_HOPS=2` for Traefik
- [x] Traefik route `fitness.home.kurup.net` and Homepage tile
- [ ] Add an Uptime Kuma check (not added; Uptime Kuma has no simple REST API here)
- [ ] Create the first (admin) account in the web UI (first signup becomes admin)
- [x] Bring it up and verify the frontend returns 200 and `/api/health` returns 200; DB,
      uploads and backups are under `${CONFIG_ROOT}/sparkyfitness`
- [ ] Install the mobile app on the phones (iOS App Store, Android APK) and connect over
      the tailnet; turn on Apple Health / Health Connect sync and any wearable
- [ ] Import existing nutrition data, check the first week's entries; a short family how-to

---

## Someday / Maybe

- **Audiobookshelf:** audiobooks and podcasts, on the same `/data` layout (maybe with WS13)
- **Frigate:** local NVR for more cameras, feeding HA (with WS15)
- **Replace Alexa:** decide in WS15's local-voice step
- **Replace Amazon Music:** e.g. Navidrome, plus where the library comes from
- **Traefik on host networking:** backends could use `localhost` instead of `192.168.1.20`
- **Pi-hole:** ad blocking and local DNS in place of the EdgeRouter's dnsmasq
- **Netdata alarms to ntfy:** resource trends; its defaults are chatty
