# Shotwell runbook

The photo library on cartman, curated in Shotwell until Immich replaces it (ROADMAP WS14).
Shotwell runs on cartman and its window shows on brookfield over waypipe.

## Where things live (cartman)

| What             | Path                                                   |
|------------------|--------------------------------------------------------|
| Photo files      | `/home/vinod/Pictures` (ZFS dataset `vkstoragepool/Pictures`) |
| Library database | `~/.local/share/shotwell/data/photo.db`                |
| From phones      | `~/Sync/Cameras/<Person>/Camera`                       |
| From elsewhere   | `~/Sync/Vinod/Photos-inbox` (email, messages, downloads) |

`photo.db` stores each photo's absolute path, so never move or remount `~/Pictures`
without rewriting those paths.

Both the photos and `photo.db` are backed up by duplicacy to B2 (homebook
`docs/runbooks/duplicacy-backup.md`) and snapshotted by ZFS.

## Setup

```bash
# cartman (homebook's desktop role does this). No recommends: gdm3 would suspend the server
sudo apt install --no-install-recommends shotwell waypipe sqlite3

# brookfield
sudo apt install waypipe
```

## Open Shotwell

From brookfield (the IP avoids the Tailscale SSH browser check):

```bash
waypipe ssh 192.168.1.20 shotwell
```

File dialogs browse cartman. To get files to brookfield, `scp -r 192.168.1.20:<dir> ~/`.

## Processing new photos

The phones' camera folders are send-only, so deleting on cartman never deletes on the
phones. Vinod's phone already backs up to Google Photos; everyone else's photos go to a
"Miscellaneous YYYY" album there.

1. **Videos out and batch (cartman).** The batch list keeps photos that sync in
   mid-session for next time.

   ```bash
   ~/Sync/Vinod/bin/video-mv -n   # dry run, then without -n
   find ~/Sync/Cameras/*/Camera -maxdepth 1 -type f \( -iname '*.jpg' -o -iname '*.jpeg' \
     -o -iname '*.png' -o -iname '*.heic' -o -iname '*.webp' -o -iname '*.dng' \) > ~/photo-batch.txt
   ```

2. **Import (Shotwell).** **File → Import From Folder…** → `~/Sync/Cameras/<Person>/Camera` →
   **Copy Photos**, one camera at a time. The import is recursive, so remove junk subfolders
   first (e.g. `Camera/thumbnails/`).
3. **Cull.** Delete bad photos, then **Edit → Empty Trash** and choose to delete the files.
4. **Delete the batch from Sync (cartman).**

   ```bash
   xargs -d '\n' rm -v < ~/photo-batch.txt
   ```

5. **Upload everyone but Vinod to Google.** Gather the kept photos in `~/upload` on cartman:

   ```bash
   mkdir -p ~/upload && grep -v '/Cameras/Vinod/' ~/photo-batch.txt | while read -r f; do
     m=$(find ~/Pictures/$(date +%Y) -name "$(basename "$f")" -print -quit)
     [ -n "$m" ] && cp -p "$m" ~/upload/
   done
   ```

   This copies originals. For photos edited in Shotwell (edits live in `photo.db`), use
   **File → Export…**, format **Current**, to `~/upload` instead. Then `scp -r
   192.168.1.20:upload ~/` on brookfield, drag it into the album on photos.google.com, and
   remove `~/upload` on both machines and `~/photo-batch.txt`.

## Photos from other sources

For photos from email, messages or downloads. Save them to `~/Sync/Vinod/Photos-inbox` on
brookfield; it syncs to cartman.

1. **Videos out and batch (cartman).**

   ```bash
   ~/Sync/Vinod/bin/video-mv -n ~/Sync/Vinod/Photos-inbox   # dry run, then without -n
   find ~/Sync/Vinod/Photos-inbox -maxdepth 1 -type f > ~/inbox-batch.txt
   ```

2. **Import (Shotwell).** **File → Import From Folder…** → `~/Sync/Vinod/Photos-inbox` →
   **Copy Photos**, as its own import so **Last Import** shows only these.
3. **Fix dates and cull.** In **Last Import**, photos without an EXIF date show the import
   date; fix them with **Photos → Adjust Date and Time…**. Delete bad ones and empty the
   Trash, deleting the files.
4. **Export for Google.** In **Last Import**, select all → **File → Export…**, format
   **Current**, to `~/upload`. Then `scp -r 192.168.1.20:upload ~/` on brookfield, drag it
   into photos.google.com, and remove `~/upload` on both machines.
5. **Empty the inbox (cartman).** This clears it on brookfield too.

   ```bash
   xargs -d '\n' rm -v < ~/inbox-batch.txt && rm ~/inbox-batch.txt
   ```
