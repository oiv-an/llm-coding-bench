import os
from datetime import datetime

PRIORITIES = ["low", "normal", "high"]
PRIORITY_RANK = {"high": 0, "normal": 1, "low": 2}


def today_date():
    v = os.environ.get("TODO_TODAY")
    if v:
        return v
    return datetime.now().strftime("%Y-%m-%d")


def parse_date(s):
    try:
        datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        return None
    # ensure real date (strptime already validates)
    return s


def validate_date(s):
    if parse_date(s) is None:
        raise ValueError("bad date")
    return s


def normalize_tags(tags):
    out = []
    seen = set()
    for t in tags or []:
        low = t.lower()
        if low not in seen:
            seen.add(low)
            out.append(low)
    return out


def make_task(task_id, title, due=None, priority="normal", tags=None):
    return {
        "id": task_id,
        "title": title.strip(),
        "done": False,
        "due": due,
        "priority": priority,
        "tags": normalize_tags(tags or []),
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
