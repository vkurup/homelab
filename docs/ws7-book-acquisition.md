# WS7: Automated Book Acquisition

Research done 2027-01-02. The goal is to replace Readarr (retired upstream, removed in
WS3) with a tool that searches NZB/torrent indexers, sends releases to SABnzbd or
Deluge, and delivers completed ebooks into the Calibre-Web library.

The current stack already has Prowlarr, SABnzbd and Deluge. The book app should sit in
front of those, not replace them.

## Short recommendation

**Shelfmark** (`ghcr.io/calibrain/shelfmark`), in its **Lite** image. It is Docker-native,
actively released, works with the existing Prowlarr/SABnzbd/Deluge setup, has a modern
multi-user request UI, and can mark books already in the Calibre library so it does not
download duplicates.

LazyLibrarian remains a reasonable fallback if audiobook or magazine management becomes
the main goal, but it is a heavier, older generation tool and its Docker image only
tracks a rolling build from GitLab rather than releases.

## Comparison

| | Shelfmark | LazyLibrarian |
|---|---|---|
| Licence / source | MIT; GitHub `calibrain/shelfmark` | GPL v3; GitLab `LazyLibrarian/LazyLibrarian` (GitHub mirror is stale) |
| Activity (2027-01-02) | Latest release `v1.9.2` (2027-01-01); ~4.4k GitHub stars; recent commits | Active GitLab commits daily; ~400 GitLab stars; **no tagged releases** |
| Container | Official GHCR image; standard and Lite variants | LinuxServer image (`lscr.io/linuxserver/lazylibrarian`, currently `version-9ab1e855`) |
| Interface | Modern web UI with a live download queue; multi-user with a request/approval flow | Older SickBeard-style web UI; single-admin oriented |
| Download clients | SABnzbd, NZBGet, qBittorrent, Deluge, Transmission, rTorrent, blackhole, Debrid | SABnzbd, NZBGet, Deluge, Transmission, qBittorrent, rTorrent, Synology |
| Indexers | Prowlarr or Jackett, plus direct sources (IRC, Soulseek/slskd, direct download, etc.) | Indexer searches (Prowlarr/Newznab/Torznab) plus built-in providers |
| Metadata | Hardcover, Open Library, Google Books, DNB, etc. | Hardcover, Open Library, LibraryThing, Goodreads (dead), optional Google Books |
| Calibre / Calibre-Web | Yes: library link, read-only "already in library" check, optionally auto-imports to a folder; also Audiobookshelf and CWA/Grimmory | Yes: imports an existing Calibre library, can write `metadata.opf`, can run Calibre auto-add/calibredb in the LinuxServer image |
| Audiobooks / magazines | Audiobooks supported | Audiobooks and magazines supported, including follow/issue monitoring |
| Memory | Standard image bundles Chromium (needs ~2 GB if using direct download); Lite avoids that | Lighter, but still Python + optional calibredb/Ghostscript |
| Setup in this stack | Point Settings → Prowlarr at `192.168.1.20:9696`, SABnzbd at the gluetun port, volumes matching `/data/torrents` and `/data/usenet`, destination into the Calibre-Web ingest path | Similar, but more settings spread across config pages |

## Why Shelfmark fits this homelab better

- **It reuses what is already here.** Prowlarr is the indexer layer and SABnzbd/Deluge
  are the clients; Shelfmark only needs the same container paths that Sonarr/Radarr use
  (`/data/torrents`, `/data/usenet`) so imports hardlink or move consistently.
- **Calibre-Web is a first-class neighbour.** Shelfmark can link to Calibre-Web in its
  header and read the Calibre library read-only to badge books already owned. The ingest
  folder can be wired to match the existing `$MEDIA_ROOT/media/books` library workflow.
- **Smaller maintenance footprint.** Versioned releases, a documented environment
  variable surface, and a clean reverse-proxy/`X-Forwarded-*` story. LazyLibrarian's
  Docker image is a rolling master build with no tags to pin to; that is a poor fit for
  the Dependabot pinning policy from WS10.
- **Less risk of downloading duplicates.** The existing-library check runs before a
  request is fulfilled and is applied to automatic requests too.
- **The "request" UI is useful later.** The family already shares Calibre-Web; Shelfmark's
  user/request model would let someone search and request a book without giving them
  admin access, which is the same reason WS9 (Seerr) is on the roadmap.

## Trade-offs and questions to settle before installing

- **Source legality / scope.** Shelfmark can use Prowlarr (indexers the family already
  uses for media) or direct-download sources. The safe configuration is Prowlarr only,
  with Direct Download disabled; that also lets us use the Lite image and avoid a
  browser process in the container.
- **Calibre write path.** Calibre-Web normally opens the library folder directly; it does
  not have a drop-folder ingest built in unless it is the Calibre-Web-Automated variant
  or a separate `calibredb` auto-add runs. The implementation step should confirm the
  cleanest path: write to a staging folder and run `calibredb add` (or use Calibre's
  auto-add folder with the container's calibredb) before pointing Shelfmark at it.
- **Format policy.** Set the preferred formats (EPUB first, then MOBI/AZW3 as needed) and
  language filters once, so the queue does not fill with unwanted PDFs.
- **Google Books key.** Google Books is optional; Hardcover needs an API token, and Open
  Library works without keys. Start with Open Library, add a key only if metadata gaps
  matter (Google Books requires an API key; Goodreads' API is gone).

## What the implementation would look like

1. Add a `shelfmark` service using `ghcr.io/calibrain/shelfmark:<pinned release>` (Lite
   variant) with `${CONFIG_ROOT}/shelfmark:/config`; mount the Calibre library read-only
   for the owned-books check and the same `/data/usenet` and `/data/torrents` paths as
   the download clients.
2. Traefik route `books-request.home.kurup.net` (or a subpath under `books.`) and a
   Homepage tile.
3. Configure Prowlarr as the indexer source, SABnzbd as the Usenet client and Deluge
   (or qBittorrent after WS12) as the torrent client; disable direct download.
4. Send completed books to a staging folder and import them with `calibredb add` (or
   Calibre auto-add) into the existing library; verify a new book shows up in
   Calibre-Web, and that an already-owned book gets the "in library" badge.
5. Pick metadata providers and formats; write the family how-to.

## Sources

- Shelfmark: <https://github.com/calibrain/shelfmark> (README, docs/configuration.md,
  docs/library-check.md checked 2027-01-02; release v1.9.2)
- LazyLibrarian: <https://gitlab.com/LazyLibrarian/LazyLibrarian> (README checked
  2027-01-02; active commits, no tags)
