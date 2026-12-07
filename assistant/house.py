"""House digest and cartman alerts: facts gathered by scripts, never raw logs.

Each source returns short lines of fact. A source that can't be reached says so in one line
instead of failing the digest. Nothing here reads .env files, crontabs or logs: the only
inputs are the inventory YAML, the public homelab repo, and service APIs.
"""

import base64
import json
import os
import re
import subprocess
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml

INVENTORY = Path(os.environ.get("INVENTORY_CLONE", "/data/home-inventory"))
HOMELAB = Path(os.environ.get("HOMELAB_CLONE", "/data/homelab"))
SCRUTINY = os.environ.get("SCRUTINY_URL", "http://192.168.1.20:8085")
NETDATA = os.environ.get("NETDATA_URL", "http://192.168.1.20:19999")
KUMA = os.environ.get("UPTIME_KUMA_URL", "http://192.168.1.20:3001")
KUMA_KEY = os.environ.get("UPTIME_KUMA_API_KEY", "")
HC_KEY = os.environ.get("HEALTHCHECKS_API_KEY", "")

DISK_FULL_PCT = 85
# Plain filesystems only. ZFS datasets report their own usage against the whole pool's free
# space, so a percentage for them means little; the pool is 4.8T with plenty free.
DISKS = ["/", "/boot/efi", "/media/vinod/wdmybook4tb"]


def get(url, headers=None, timeout=15):
    req = urllib.request.Request(url, headers=headers or {})
    return urllib.request.urlopen(req, timeout=timeout).read().decode()


def as_date(v):
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        return None


# --- home-inventory --------------------------------------------------------------------

def inventory_lines(today: date, items_dir: Path | None = None):
    items_dir = items_dir or INVENTORY / "items"
    overdue, soon, warranty = [], [], []
    for path in sorted(items_dir.glob("*.yaml")):
        item = yaml.safe_load(path.read_text()) or {}
        if item.get("retired_date"):
            continue
        name = item.get("name", path.stem)
        tasks = item.get("maintenance") or []
        tasks = [tasks] if isinstance(tasks, dict) else tasks
        for t in tasks:
            if not isinstance(t, dict) or not (due := as_date(t.get("next_due"))):
                continue
            label = f"{name}: {t.get('task') or 'service'}"
            if due < today:
                overdue.append((due, f"{label} (due {due:%b %d, %Y})"))
            elif due <= today + timedelta(30):
                soon.append((due, f"{label} (due {due:%b %d})"))
        w = as_date(item.get("warranty_expires"))
        if w and today <= w <= today + timedelta(90):
            warranty.append((w, f"{name} (ends {w:%b %d, %Y})"))

    lines = ["House:"]
    for title, rows in (("Overdue", overdue), ("Due in 30 days", soon),
                        ("Warranty ends in 90 days", warranty)):
        if rows:
            lines.append(f"  {title}:")
            lines += [f"    {text}" for _, text in sorted(rows)]
    if len(lines) == 1:
        lines.append("  Nothing overdue or ending soon")
    return lines


# --- ROADMAP ---------------------------------------------------------------------------

def roadmap_lines(today: date, repo: Path | None = None):
    repo = repo or HOMELAB
    text = (repo / "ROADMAP.md").read_text()
    order = re.search(r"\*\*Order[^*]*\*\*(.*?)\n\n", text, re.S)
    priority = list(dict.fromkeys(re.findall(r"WS\d+", order[1]))) if order else []
    sections = dict(re.findall(r"^## (WS\d+): (.+)$", text, re.M))
    if "WS31" in sections and "WS31" not in priority:
        priority.append("WS31")

    lines = ["Roadmap (priority order):"]
    for ws in priority:
        if ws not in sections:
            continue  # finished and moved to ROADMAP-done.md
        body = text.split(f"## {ws}:", 1)[1].split("\n## ", 1)[0]
        open_items = len(re.findall(r"^\s*- \[ \]", body, re.M))
        last = subprocess.run(
            ["git", "-C", str(repo), "log", "-1", "--format=%cs", "-E", f"--grep={ws}([^0-9]|$)"],
            capture_output=True, text=True).stdout.strip()
        age = f"{(today - date.fromisoformat(last)).days} days since a commit" if last else "no commits"
        lines.append(f"  {ws} {sections[ws]}: {open_items} open, {age}")
    return lines


# --- cartman health --------------------------------------------------------------------

def scrutiny_problems(now: datetime):
    out = {}
    summary = json.loads(get(f"{SCRUTINY}/api/summary"))["data"]["summary"]
    for wwn, v in summary.items():
        dev = v["device"]
        if dev.get("archived"):
            continue
        name = f"{dev.get('device_name')} {dev.get('model_name')}"
        if dev.get("device_status", 0) != 0:
            out[f"scrutiny:{wwn}"] = f"Disk {name}: SMART status failed (Scrutiny)"
        collected = (v.get("smart") or {}).get("collector_date")
        if collected:
            age = now - datetime.fromisoformat(collected.replace("Z", "+00:00"))
            if age > timedelta(days=3):
                out[f"scrutiny-stale:{wwn}"] = f"Disk {name}: no SMART data for {age.days} days"
    return out


def disk_usage():
    usage = {}
    for mount in DISKS:
        try:
            raw = json.loads(get(f"{NETDATA}/api/v1/data?chart=disk_space.{mount}&points=1&after=-60&format=json"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue  # netdata dropped the chart (unmounted disk): not a problem itself
            raise
        labels, row = raw["labels"], raw["data"][0]
        avail, used = row[labels.index("avail")], row[labels.index("used")]
        usage[mount] = round(used / (used + avail) * 100) if used + avail else 0
    return usage


def disk_problems():
    return {f"disk:{m}": f"Disk {m} is {pct}% full" for m, pct in disk_usage().items()
            if pct >= DISK_FULL_PCT}


def kuma_problems():
    if not KUMA_KEY:
        return {}
    auth = base64.b64encode(f":{KUMA_KEY}".encode()).decode()
    text = get(f"{KUMA}/metrics", {"Authorization": f"Basic {auth}"})
    out = {}
    for m in re.finditer(r'^monitor_status\{([^}]*)\}\s+(\d+)', text, re.M):
        name = re.search(r'monitor_name="([^"]*)"', m[1])
        if name and m[2] == "0":
            out[f"kuma:{name[1]}"] = f"{name[1]} is down (Uptime Kuma)"
    return out


def healthchecks_problems():
    if not HC_KEY:
        return {}
    checks = json.loads(get("https://healthchecks.io/api/v3/checks/", {"X-Api-Key": HC_KEY}))
    return {f"hc:{c['name']}": f"{c['name']} is {c['status']} (healthchecks.io)"
            for c in checks["checks"] if c["status"] == "down"}


# name -> (function, the id prefixes its problems use)
SOURCES = {"Scrutiny": (lambda: scrutiny_problems(datetime.now(timezone.utc)),
                        ("scrutiny:", "scrutiny-stale:")),
           "netdata": (disk_problems, ("disk:",)),
           "Uptime Kuma": (kuma_problems, ("kuma:",)),
           "healthchecks.io": (healthchecks_problems, ("hc:",))}


def problems():
    """All current problems keyed by a stable id, and the names of unreachable sources."""
    found, unreachable = {}, []
    for name, (fn, _) in SOURCES.items():
        try:
            found.update(fn())
        except Exception as e:
            print(f"house: {name}: {type(e).__name__}: {e}", flush=True)
            unreachable.append(name)
    return found, unreachable


def carry_over(previous: dict, current: dict, unreachable: list[str]):
    """Keep an unreachable source's previous problems, so an outage isn't read as a fix."""
    prefixes = tuple(p for n in unreachable for p in SOURCES[n][1])
    return {**{k: v for k, v in previous.items() if k.startswith(prefixes)}, **current}


def health_lines():
    found, unreachable = problems()
    lines = ["Cartman:"]
    lines += [f"  {p}" for p in found.values()] or ["  No problems found"]
    try:
        usage = disk_usage()
        lines.append("  Disks: " + ", ".join(f"{m} {p}%" for m, p in usage.items()))
    except Exception:
        pass
    off = [n for n, k in (("Uptime Kuma", KUMA_KEY), ("healthchecks.io", HC_KEY)) if not k]
    if off:
        lines.append(f"  Not checked (no API key yet): {', '.join(off)}")
    if unreachable:
        lines.append(f"  Couldn't reach: {', '.join(unreachable)}")
    return lines


def house_digest(today: date):
    lines = [f"Week ending {(today - timedelta(1)):%b %d}", ""]
    for part in (lambda: inventory_lines(today), lambda: roadmap_lines(today), health_lines):
        try:
            lines += part()
        except Exception as e:
            lines.append(f"(a section failed: {type(e).__name__}: {e})")
        lines.append("")
    return "House digest", "\n".join(lines).rstrip()


def changes(previous: dict, current: dict):
    """New and resolved problems since the last check."""
    new = [current[k] for k in current if k not in previous]
    resolved = [previous[k] for k in previous if k not in current]
    return new, resolved
