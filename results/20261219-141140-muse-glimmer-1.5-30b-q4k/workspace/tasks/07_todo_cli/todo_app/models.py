import copy
import re
from datetime import date, datetime


PRIORITIES = ["low", "normal", "high"]
PRIORITY_RANK = {"high": 0, "normal": 1, "low": 2}


def parse_date(s):
    """Return s if it is a strict YYYY-MM-DD real date, else None."""
    if not isinstance(s, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return None
    try:
        datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        return None
    return s


def today():
    env = __import__("os").environ.get("TODO_TODAY")
    if env is not None:
        parsed = parse_date(env)
        if parsed is None:
            raise ValueError(f"bad TODO_TODAY: {env}")
        return parsed
    return date.today().isoformat()


def normalize_tags(tags):
    seen = []
    for tag in tags or []:
        t = tag.lower()
        if t not in seen:
            seen.append(t)
    return seen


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
    mark = "x" if t.get("done") else " "
    line = f"#{t['id']} [{mark}] {t['title']}"
    if t.get("due"):
        line += f" due:{t['due']}"
    if t.get("priority", "normal") != "normal":
        line += f" !{t['priority']}"
    for tag in t.get("tags", []):
        line += f" #{tag}"
    return line
