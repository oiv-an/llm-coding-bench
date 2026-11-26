import re
from datetime import date

PRIORITIES = ["low", "normal", "high"]
PRIORITY_RANK = {"high": 0, "normal": 1, "low": 2}

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class TodoError(Exception):
    """User-facing error: printed as 'Error: <msg>' with exit code 1."""


def parse_date(s):
    """Return the normalized 'YYYY-MM-DD' string or raise TodoError."""
    if s is None or not _DATE_RE.match(s):
        raise TodoError(f"invalid date: {s!r} (expected YYYY-MM-DD)")
    try:
        date.fromisoformat(s)
    except ValueError:
        raise TodoError(f"invalid date: {s!r}")
    return s


def parse_priority(p):
    if p not in PRIORITIES:
        raise TodoError(f"invalid priority: {p!r} (expected low, normal or high)")
    return p


def parse_title(title):
    t = (title or "").strip()
    if not t:
        raise TodoError("title must not be empty")
    return t


def normalize_tags(tags):
    out = []
    for tag in tags or []:
        t = str(tag).strip().lower()
        if t.startswith("#"):
            t = t[1:]
        if not t:
            raise TodoError("tag must not be empty")
        if t not in out:
            out.append(t)
    return out


def make_task(task_id, title, due=None, priority="normal", tags=None):
    return {
        "id": task_id,
        "title": title,
        "done": False,
        "due": due,
        "priority": priority,
        "tags": normalize_tags(tags),
    }


def normalize_task(t):
    """Bring a task loaded from any (old or new) file format to the current shape."""
    tags = []
    for tag in t.get("tags") or []:
        tag = str(tag).strip().lower()
        if tag and tag not in tags:
            tags.append(tag)
    priority = t.get("priority") or "normal"
    if priority not in PRIORITIES:
        priority = "normal"
    return {
        "id": int(t["id"]),
        "title": str(t.get("title", "")),
        "done": bool(t.get("done", False)),
        "due": t.get("due") or None,
        "priority": priority,
        "tags": tags,
    }


def format_task(t):
    mark = "x" if t["done"] else " "
    line = f"#{t['id']} [{mark}] {t['title']}"
    if t.get("due"):
        line += f" due:{t['due']}"
    if t["priority"] != "normal":
        line += f" !{t['priority']}"
    for tag in t["tags"]:
        line += f" #{tag}"
    return line
