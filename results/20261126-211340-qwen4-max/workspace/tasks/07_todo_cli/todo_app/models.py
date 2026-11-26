import re
from datetime import datetime

PRIORITIES = ["low", "normal", "high"]
PRIORITY_ORDER = {"high": 0, "normal": 1, "low": 2}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_date(s):
    """Validate strict YYYY-MM-DD; raise ValueError on anything invalid."""
    if not isinstance(s, str) or not DATE_RE.match(s):
        raise ValueError(f"bad date: {s!r}")
    try:
        datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"bad date: {s!r}")
    return s


def normalize_tags(tags):
    seen = set()
    out = []
    for tag in tags or []:
        tag = tag.lower()
        if tag not in seen:
            seen.add(tag)
            out.append(tag)
    return out


def normalize_task(t):
    return {
        "id": t["id"],
        "title": t["title"],
        "done": bool(t.get("done", False)),
        "due": t.get("due") or None,
        "priority": t.get("priority") or "normal",
        "tags": normalize_tags(t.get("tags")),
    }


def make_task(task_id, title, due=None, priority="normal", tags=None):
    return {
        "id": task_id,
        "title": title,
        "done": False,
        "due": due,
        "priority": priority,
        "tags": normalize_tags(tags),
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
