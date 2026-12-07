"""The scheduled and on-request messages, built from check-ins with plain arithmetic.

No model is involved: these carry health data, and the rules they apply are the ones written
in life/fitness/plan.md, not anything generated.
"""

from collections import defaultdict
from datetime import date, timedelta

from checkins import TASKS, Checkin

SHORT = {"can't": "x", "with pain": "p", "easy": "e"}


def between(cs, start: date, end: date, kind=None):
    """Check-ins with start <= day < end."""
    return [c for c in cs if start <= c.when.date() < end and (kind is None or c.kind == kind)]


def avg(values):
    return round(sum(values) / len(values), 1) if values else None


def pace(seconds):
    return f"{seconds // 60}:{seconds % 60:02d}"


# --- running ---------------------------------------------------------------------------

def running_lines(cs, start, end):
    runs = between(cs, start, end, "run")
    prev = between(cs, start - timedelta(7), start, "run")
    miles = round(sum(r.data.get("miles", 0) for r in runs), 1)
    prev_miles = round(sum(r.data.get("miles", 0) for r in prev), 1)
    lines = [f"Running: {miles} mi in {len(runs)} run{'s' if len(runs) != 1 else ''}"
             + (f" (last week {prev_miles})" if prev else "")]
    for r in runs:
        bits = [r.when.strftime("%a"), f"{r.data.get('miles', '?')} mi"]
        if "type" in r.data:
            bits.append(r.data["type"])
        if "pace" in r.data:
            bits.append(pace(r.data["pace"]) + "/mi")
        lines.append("  " + " ".join(bits))

    flags = []
    if prev_miles and miles > prev_miles * 1.10:
        flags.append(f"mileage up {round((miles / prev_miles - 1) * 100)}% (rule: 10%)")
    sore_days = {c.when.date() for c in between(cs, start, end, "legs")
                 if c.data.get("score", 0) >= 3}
    if len(sore_days) >= 2:
        flags.append(f"leg pain 3+ on {len(sore_days)} days: hold this week's mileage")
    lines.append("  Flags: " + ("; ".join(flags) if flags else "none"))
    return lines


# --- shoulder --------------------------------------------------------------------------

def pt_counts(cs, start, end):
    per_day = defaultdict(int)
    for c in between(cs, start, end, "pt"):
        per_day[c.when.date()] += c.data.get("sessions", 1)
    days = (end - start).days
    full = sum(1 for n in per_day.values() if n >= 2)
    return (f"PT: {len(per_day)} of {days} days, {sum(per_day.values())} of {days * 2} "
            f"sessions, {full} full days")


def baseline(cs, start, end):
    return avg([c.data["score"] for c in between(cs, start, end, "shoulder") if "score" in c.data])


def latest_fn(cs, before: date):
    """The newest function rating from a day before `before`."""
    fns = [c for c in cs if c.kind == "fn" and c.data.get("ratings") and c.when.date() < before]
    return fns[-1] if fns else None


def fn_line(c: Checkin):
    r = c.data["ratings"]
    return ", ".join(f"{t} {r[t]}" for t in TASKS if t in r)


def fn_changes(old: Checkin, new: Checkin):
    changes = []
    for t in TASKS:
        a, b = old.data["ratings"].get(t), new.data["ratings"].get(t)
        if a and b and a != b:
            changes.append(f"{t}: {a} -> {b}")
    return changes


def qd_scores(cs, start, end):
    return [c for c in between(cs, start, end, "qd") if "score" in c.data]


def shoulder_lines(cs, start, end, today):
    b, pb = baseline(cs, start, end), baseline(cs, start - timedelta(7), start)
    lines = ["Shoulder:"]
    lines.append(f"  Baseline pain: {b if b is not None else 'no entries'}"
                 + (f" (last week {pb})" if pb is not None else ""))
    flares = between(cs, start, end, "flare")
    lines.append(f"  10/10 flares: {len(flares)}")
    lines += [f"    {f.when:%a}: {f.text}" for f in flares]
    lines.append("  " + pt_counts(cs, start, end))

    fn = latest_fn(cs, end)
    if fn:
        lines.append(f"  Function ({fn.when:%b %d}): {fn_line(fn)}")
        earlier = latest_fn(cs, fn.when.date())  # the previous rating
        if earlier and fn_changes(earlier, fn):
            lines.append("    since " + earlier.when.strftime("%b %d") + ": "
                         + "; ".join(fn_changes(earlier, fn)))
    qds = qd_scores(cs, today - timedelta(60), end)
    if qds:
        lines.append("  QuickDASH: " + ", ".join(f"{q.data['score']:g} ({q.when:%b %d})"
                                                 for q in qds[-3:]))
    return lines


def prompts(cs, today):
    out = ["This week's function check, reply with e.g.:",
           "  fn: football x, dishes p, seatbelt e, hoodie e, belt p   (x can't, p pain, e easy)"]
    qds = [c for c in cs if c.kind == "qd" and "score" in c.data]
    if not qds or (today - qds[-1].when.date()).days >= 13:
        out.append("QuickDASH due: reply qd: followed by the 11 answers (1-5)")
    return out


# --- writing ---------------------------------------------------------------------------

def writing_lines(cs, start, end, last_post: date | None, today):
    lines = ["Writing:"]
    if last_post:
        lines.append(f"  Last post {last_post:%b %d, %Y} ({(today - last_post).days} days ago)")
    ideas = between(cs, start, end, "idea")
    lines.append(f"  Ideas captured this week: {len(ideas)}")
    reasons = [c.data["reason"] for c in between(cs, today - timedelta(28), end, "writing")
               if "reason" in c.data]
    if reasons:
        counts = {r: reasons.count(r) for r in ("busy", "stuck", "skipped") if r in reasons}
        lines.append("  Missed slots, last 4 weeks: "
                     + ", ".join(f"{r} {n}" for r, n in counts.items()))
    return lines


def pick_idea(cs, ideas_file: list[str], today):
    recent = [c.text.splitlines()[0] for c in between(cs, today - timedelta(14), today + timedelta(1), "idea")]
    if recent:
        return recent[-1]
    if ideas_file:
        return ideas_file[today.isocalendar().week % len(ideas_file)]
    return None


# --- the messages ----------------------------------------------------------------------

def life_digest(cs, today: date, last_post: date | None):
    """Sunday digest: the seven days up to and including yesterday."""
    end, start = today, today - timedelta(7)
    lines = [f"Week of {start:%b %d} - {(end - timedelta(1)):%b %d}", ""]
    lines += running_lines(cs, start, end) + [""]
    lines += shoulder_lines(cs, start, end, today) + [""]
    lines += writing_lines(cs, start, end, last_post, today) + [""]
    lines += prompts(cs, today)
    return "Life digest", "\n".join(lines)


def pt_summary(cs, today: date, days=14):
    """One page for a PT visit: the last `days` days, by week."""
    start, end = today - timedelta(days), today + timedelta(1)
    lines = [f"Shoulder summary, {start:%b %d} - {today:%b %d}", ""]
    lines.append(pt_counts(cs, start, end))
    for wk in range(start.toordinal(), end.toordinal(), 7):
        ws = date.fromordinal(wk)
        we = min(ws + timedelta(7), end)
        b = baseline(cs, ws, we)
        lines.append(f"Baseline pain {ws:%b %d}-{(we - timedelta(1)):%b %d}: "
                     f"{b if b is not None else 'no entries'}")
    flares = between(cs, start, end, "flare")
    lines.append(f"10/10 flares: {len(flares)}")
    lines += [f"  {f.when:%b %d}: {f.text}" for f in flares]
    fns = [c for c in between(cs, start, end, "fn") if c.data.get("ratings")]
    if fns:
        lines.append(f"Function now ({fns[-1].when:%b %d}): {fn_line(fns[-1])}")
        if len(fns) > 1 and fn_changes(fns[0], fns[-1]):
            lines.append(f"  changed since {fns[0].when:%b %d}: " + "; ".join(fn_changes(fns[0], fns[-1])))
    qds = qd_scores(cs, start - timedelta(28), end)
    if qds:
        lines.append("QuickDASH: " + ", ".join(f"{q.data['score']:g} ({q.when:%b %d})" for q in qds))
    notes = [c for c in between(cs, start, end, "note") if "shoulder" in c.text.lower()]
    if notes:
        lines.append("Notes:")
        lines += [f"  {n.when:%b %d}: {n.text}" for n in notes]
    return "Shoulder summary", "\n".join(lines)


def writing_prompt(cs, today: date, last_post: date | None, ideas_file: list[str]):
    """Friday evening: tomorrow's slot and one idea."""
    lines = ["Writing slot tomorrow, after your run: 45 min, ~300 words, ship it."]
    if last_post:
        lines.append(f"{(today - last_post).days} days since your last post.")
    idea = pick_idea(cs, ideas_file, today)
    if idea:
        lines.append(f"Idea: {idea}")
    return "Writing tomorrow", "\n".join(lines)


def writing_check(today: date, last_post: date | None):
    """Saturday afternoon: only if nothing was published today."""
    if last_post and last_post >= today:
        return None
    return ("Writing slot",
            "No post yet today. Busy, stuck, or skipped? Reply writing: busy / stuck / skipped\n"
            "(Still time: a 300-word post counts.)")
