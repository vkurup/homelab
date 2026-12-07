"""Phone check-ins -> life repo.

Subscribes to the inbound ntfy topic, appends each message to inbox/YYYY-MM.md in a clone of
the life repo, commits, pushes to the bare repo, and acknowledges on the outbound topic.
Messages are stored verbatim; parsing them is the digest scripts' job, so a typo never loses
a check-in.
"""

import json
import os
import subprocess
import time
import urllib.request
from datetime import datetime
from pathlib import Path

NTFY = os.environ["NTFY_URL"].rstrip("/")
TOPIC_IN = os.environ["ASSISTANT_TOPIC_IN"]
TOPIC_OUT = os.environ["ASSISTANT_TOPIC_OUT"]
BARE = os.environ.get("LIFE_BARE", "/repo/life.git")
CLONE = Path(os.environ.get("LIFE_CLONE", "/data/life"))
# The last ntfy message id handled, so a restart resumes from ntfy's cache instead of
# dropping or duplicating check-ins.
STATE = Path(os.environ.get("STATE_FILE", "/data/last_id"))

KNOWN = {"idea", "run", "legs", "pt", "shoulder", "flare", "fn", "qd", "note"}


def git(*args):
    subprocess.run(["git", "-C", str(CLONE), *args], check=True, capture_output=True)


def ensure_clone():
    if not (CLONE / ".git").exists():
        subprocess.run(["git", "clone", "-q", BARE, str(CLONE)], check=True)
    git("config", "user.name", "assistant")
    git("config", "user.email", "assistant@cartman")
    git("config", "pull.rebase", "true")


def prefix(text):
    head = text.split(":", 1)[0].strip().lower() if ":" in text else ""
    return head if head in KNOWN else None


def record(msg):
    text = msg.get("message", "").strip()
    if not text:
        return
    when = datetime.fromtimestamp(msg["time"])
    lines = text.splitlines()
    entry = f"- {when:%Y-%m-%d %H:%M} {lines[0]}\n" + "".join(f"  {l}\n" for l in lines[1:])

    # Pull first: edits pushed from brookfield must not cause a rejected push.
    git("pull", "-q")
    path = CLONE / "inbox" / f"{when:%Y-%m}.md"
    path.parent.mkdir(exist_ok=True)
    with path.open("a") as f:
        f.write(entry)
    kind = prefix(text)
    git("add", str(path))
    git("commit", "-q", "-m", f"inbox: {kind or 'note'} {when:%Y-%m-%d %H:%M}")
    git("push", "-q")
    ack(f"logged: {kind}" if kind else "logged, but no known prefix "
        f"({', '.join(sorted(KNOWN))}). Kept as written.")


def ack(text):
    req = urllib.request.Request(f"{NTFY}/{TOPIC_OUT}", data=text.encode(), method="POST")
    req.add_header("Tags", "white_check_mark")
    urllib.request.urlopen(req, timeout=10).read()


def subscribe():
    since = STATE.read_text().strip() if STATE.exists() else "all"
    url = f"{NTFY}/{TOPIC_IN}/json?since={since}"
    with urllib.request.urlopen(url, timeout=90) as resp:
        for raw in resp:
            msg = json.loads(raw)
            if msg.get("event") != "message":
                continue  # open / keepalive
            record(msg)
            STATE.write_text(msg["id"])


def main():
    ensure_clone()
    delay = 5
    while True:
        try:
            subscribe()
            delay = 5
        except Exception as e:  # network blips, ntfy restarts: reconnect with backoff
            print(f"listener: {type(e).__name__}: {e}; retrying in {delay}s", flush=True)
            time.sleep(delay)
            delay = min(delay * 2, 300)


if __name__ == "__main__":
    main()
