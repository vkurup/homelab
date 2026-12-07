"""Parse the life repo's inbox/YYYY-MM.md files into structured check-ins.

The inbox holds messages exactly as typed. Parsing is forgiving: anything it can't read is
kept as a plain note, never dropped, and the formats below are the only contract.

  run: 4mi easy 9:40/mi     legs 2 / legs: 2      shoulder 3     pt: done (x2 for two)
  flare: reaching into the back seat              idea: ...      note: ...
  fn: football x, dishes p, seatbelt e, hoodie easy, belt pain
  qd: 2 1 3 1 1 2 2 1 1 2 1   (11 QuickDASH answers, 1-5)  or  qd: 18 (a score)
  writing: busy | stuck | skipped
"""

import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

KINDS = {"idea", "run", "legs", "pt", "shoulder", "flare", "fn", "qd", "note", "writing"}

# Fixed function-task list (life/fitness/plan.md); a word in the check-in matches by prefix.
TASKS = ["football", "dishes", "seatbelt", "hoodie", "belt"]
RATINGS = {"x": "can't", "cant": "can't", "can't": "can't", "no": "can't",
           "p": "with pain", "pain": "with pain",
           "e": "easy", "easy": "easy", "ok": "easy"}

LINE = re.compile(r"^- (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) (.*)$")


@dataclass
class Checkin:
    when: datetime
    kind: str          # one of KINDS
    text: str          # everything after the prefix
    data: dict = field(default_factory=dict)


def load(inbox: Path) -> list[Checkin]:
    out = []
    for path in sorted(inbox.glob("*.md")):
        current = None
        for raw in path.read_text().splitlines():
            m = LINE.match(raw)
            if m:
                current = parse(datetime.strptime(m[1], "%Y-%m-%d %H:%M"), m[2])
                out.append(current)
            elif current and raw.startswith("  "):
                current.text += "\n" + raw[2:]
    return sorted(out, key=lambda c: c.when)


def split_prefix(text: str) -> tuple[str | None, str]:
    """'legs: 2', 'legs 2' and 'Legs:2' all give ('legs', '2')."""
    m = re.match(r"\s*([A-Za-z]+)\s*:?\s*(.*)", text, re.S)
    if m and m[1].lower() in KINDS:
        return m[1].lower(), m[2].strip()
    return None, text.strip()


def parse(when: datetime, text: str) -> Checkin:
    kind, rest = split_prefix(text)
    c = Checkin(when, kind or "note", rest)
    try:
        c.data = PARSERS.get(c.kind, lambda r: {})(rest)
    except ValueError:
        c.data = {}
    return c


def _score(rest):
    m = re.search(r"\b(10|\d)\b", rest)
    if not m:
        raise ValueError
    return {"score": int(m[1])}


def _run(rest):
    d = {}
    p = re.search(r"\b(\d{1,2}):(\d{2})\s*/?\s*(?:mi)?", rest)
    # Distance: a number with a unit, else the first number that isn't part of the pace.
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:mi|miles?)\b", rest) or re.search(
        r"(\d+(?:\.\d+)?)", re.sub(r"\d{1,2}:\d{2}", " ", rest))
    if m:
        d["miles"] = float(m[1])
    if p:
        d["pace"] = int(p[1]) * 60 + int(p[2])
    for word in ("easy", "tempo", "long", "intervals", "race", "tt", "trial"):
        if re.search(rf"\b{word}\b", rest, re.I):
            d["type"] = "time trial" if word in ("tt", "trial") else word
            break
    return d


def _pt(rest):
    m = re.search(r"x\s*(\d)", rest)
    return {"sessions": int(m[1]) if m else 1}


def _fn(rest):
    ratings = {}
    for part in re.split(r"[,;]", rest):
        words = part.strip().lower().split()
        if len(words) < 2:
            continue
        task = next((t for t in TASKS if t.startswith(words[0]) or words[0].startswith(t)), None)
        rating = RATINGS.get(" ".join(words[1:])) or RATINGS.get(words[-1])
        if task and rating:
            ratings[task] = rating
    return {"ratings": ratings}


def _qd(rest):
    nums = [int(n) for n in re.findall(r"\d+", rest)]
    if len(nums) == 1:
        return {"score": float(nums[0])}
    answers = [n for n in nums if 1 <= n <= 5]
    # QuickDASH is valid with at most one of its 11 items missing.
    if len(answers) < 10 or len(answers) != len(nums):
        raise ValueError
    return {"score": round((sum(answers) / len(answers) - 1) * 25, 1)}


def _writing(rest):
    word = rest.strip().lower().split()[0] if rest.strip() else ""
    return {"reason": word} if word in ("busy", "stuck", "skipped") else {}


PARSERS = {"run": _run, "legs": _score, "shoulder": _score, "pt": _pt,
           "fn": _fn, "qd": _qd, "writing": _writing}
