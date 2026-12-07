"""The assistant: phone check-ins in, scheduled messages out.

- Listener: each message on the inbound ntfy topic is appended verbatim to
  inbox/YYYY-MM.md in a clone of the life repo, committed, pushed to the bare repo, and
  acknowledged. A few words are commands instead (COMMANDS) and are not logged.
- Scheduler: sends the messages in messages.py at fixed local times (JOBS).

Both share one git clone, so git work is serialised with a lock.
"""

import json
import os
import re
import subprocess
import threading
import time
import traceback
import urllib.request
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

import checkins
import house
import messages

NTFY = os.environ["NTFY_URL"].rstrip("/")
TOPIC_IN = os.environ["ASSISTANT_TOPIC_IN"]
TOPIC_OUT = os.environ["ASSISTANT_TOPIC_OUT"]
BARE = os.environ.get("LIFE_BARE", "/repo/life.git")
CLONE = Path(os.environ.get("LIFE_CLONE", "/data/life"))
# Read-only sources for the house digest: (source, clone). homelab comes from its public
# GitHub repo rather than a mount, so the container never sees cartman's homelab/.env.
READ_ONLY = [(os.environ.get("INVENTORY_BARE", "/repo/home-inventory.git"), house.INVENTORY),
             (os.environ.get("HOMELAB_REPO", "https://github.com/vkurup/homelab.git"), house.HOMELAB)]
FEED = os.environ.get("BLOG_FEED", "https://kurup.com/index.xml")
# Resume points, so a restart neither drops nor repeats check-ins or scheduled messages.
LAST_ID = Path("/data/last_id")
JOB_STATE = Path("/data/jobs.json")
PROBLEMS = Path("/data/problems.json")
ALERT_EVERY = timedelta(hours=1)

GIT = threading.Lock()

# (name, weekday Mon=0, hour, minute). A job missed while the container was down still runs
# if it's less than LATE_LIMIT late; older ones are skipped rather than sent stale.
JOBS = [("life_digest", 6, 7, 0), ("house_digest", 6, 7, 5),
        ("writing_prompt", 4, 18, 0), ("writing_check", 5, 14, 0)]
LATE_LIMIT = timedelta(hours=6)


# --- git and data ----------------------------------------------------------------------

def git(*args, repo=CLONE):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def clone(source, dest):
    if not (dest / ".git").exists():
        subprocess.run(["git", "clone", "-q", source, str(dest)], check=True)


def refresh_read_only():
    for source, dest in READ_ONLY:
        clone(source, dest)
        git("pull", "-q", "--ff-only", repo=dest)


def ensure_clone():
    clone(BARE, CLONE)
    git("config", "user.name", "assistant")
    git("config", "user.email", "assistant@cartman")
    git("config", "pull.rebase", "true")


def load_checkins():
    with GIT:
        git("pull", "-q")
        return checkins.load(CLONE / "inbox")


def ideas_file():
    path = CLONE / "writing" / "ideas.md"
    if not path.exists():
        return []
    return [l[2:].strip() for l in path.read_text().splitlines() if l.startswith("- ")]


def last_post():
    """Date of the newest post in the blog's public feed, or None if it can't be read."""
    try:
        xml = urllib.request.urlopen(FEED, timeout=20).read().decode()
        dates = [parsedate_to_datetime(d).date() for d in re.findall(r"<pubDate>([^<]+)", xml)]
        return max(dates) if dates else None
    except Exception as e:
        print(f"feed: {type(e).__name__}: {e}", flush=True)
        return None


# --- ntfy ------------------------------------------------------------------------------

def send(title, body):
    req = urllib.request.Request(f"{NTFY}/{TOPIC_OUT}", data=body.encode(), method="POST")
    req.add_header("Title", title)
    urllib.request.urlopen(req, timeout=10).read()


def build(name, today=None):
    today = today or date.today()
    cs = load_checkins()
    if name == "life_digest":
        return messages.life_digest(cs, today, last_post())
    if name == "writing_prompt":
        return messages.writing_prompt(cs, today, last_post(), ideas_file())
    if name == "writing_check":
        return messages.writing_check(today, last_post())
    if name == "summary":
        return messages.pt_summary(cs, today)
    if name == "house_digest":
        with GIT:
            refresh_read_only()
        return house.house_digest(today)
    raise KeyError(name)


# Words that ask for a message now instead of being logged.
COMMANDS = {"digest": "life_digest", "summary": "summary", "prompt": "writing_prompt",
            "house": "house_digest"}


def record(msg):
    text = msg.get("message", "").strip()
    if not text:
        return
    word = text.lower().rstrip(":").strip()
    if word in COMMANDS:
        # A failing command is reported, not retried: retrying would resend it forever.
        try:
            out = build(COMMANDS[word])
        except Exception as e:
            traceback.print_exc()
            out = ("Error", f"{word} failed: {type(e).__name__}: {e}")
        send(*(out or ("Nothing to send", "Nothing to send right now.")))
        return

    when = datetime.fromtimestamp(msg["time"])
    lines = text.splitlines()
    entry = f"- {when:%Y-%m-%d %H:%M} {lines[0]}\n" + "".join(f"  {l}\n" for l in lines[1:])
    kind, _ = checkins.split_prefix(text)
    with GIT:
        # Pull first: edits pushed from brookfield must not cause a rejected push.
        git("pull", "-q")
        path = CLONE / "inbox" / f"{when:%Y-%m}.md"
        path.parent.mkdir(exist_ok=True)
        with path.open("a") as f:
            f.write(entry)
        git("add", str(path))
        git("commit", "-q", "-m", f"inbox: {kind or 'note'} {when:%Y-%m-%d %H:%M}")
        git("push", "-q")
    send("Logged", f"logged: {kind}" if kind else
         f"logged, but no known prefix ({', '.join(sorted(checkins.KINDS))}). Kept as written.")


def listen():
    since = LAST_ID.read_text().strip() if LAST_ID.exists() else "all"
    with urllib.request.urlopen(f"{NTFY}/{TOPIC_IN}/json?since={since}", timeout=90) as resp:
        for raw in resp:
            msg = json.loads(raw)
            if msg.get("event") != "message":
                continue  # open / keepalive
            record(msg)
            LAST_ID.write_text(msg["id"])


# --- scheduler -------------------------------------------------------------------------

def due(now: datetime, state: dict):
    for name, weekday, hour, minute in JOBS:
        at = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        at -= timedelta(days=(now.weekday() - weekday) % 7)
        if at <= now < at + LATE_LIMIT and state.get(name) != at.isoformat():
            yield name, at


def check_alerts():
    """Message only about problems that appeared or cleared since the last check."""
    previous = json.loads(PROBLEMS.read_text()) if PROBLEMS.exists() else {}
    found, unreachable = house.problems()
    current = house.carry_over(previous, found, unreachable)
    new, resolved = house.changes(previous, current)
    if new:
        send("Cartman: problem", "\n".join(new))
    if resolved:
        send("Cartman: resolved", "\n".join(resolved))
    PROBLEMS.write_text(json.dumps(current))


def schedule_loop():
    last_alert = datetime.min
    while True:
        if datetime.now() - last_alert >= ALERT_EVERY:
            last_alert = datetime.now()
            try:
                check_alerts()
            except Exception:
                traceback.print_exc()
        try:
            state = json.loads(JOB_STATE.read_text()) if JOB_STATE.exists() else {}
            for name, at in due(datetime.now(), state):
                out = build(name, at.date())
                if out:
                    send(*out)
                state[name] = at.isoformat()
                JOB_STATE.write_text(json.dumps(state))
        except Exception:
            traceback.print_exc()
        time.sleep(30)


def main():
    ensure_clone()
    threading.Thread(target=schedule_loop, daemon=True).start()
    delay = 5
    while True:
        try:
            listen()
            delay = 5
        except Exception as e:  # network blips, ntfy restarts: reconnect with backoff
            print(f"listener: {type(e).__name__}: {e}; retrying in {delay}s", flush=True)
            time.sleep(delay)
            delay = min(delay * 2, 300)


if __name__ == "__main__":
    main()
