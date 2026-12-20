from datetime import datetime

PRIORITIES = ["low", "normal", "high"]
ORDER = {"high": 0, "normal": 1, "low": 2}


def parse_date(s):
    try:
        datetime.strptime(s, "%Y-%m-%d")
        return s
    except (ValueError, TypeError):
        return None


def make_task(task_id, title, due=None, priority="normal", tags=None):
    return {
        "id": task_id,
        "title": title,
        "done": False,
        "due": due,
        "priority": priority,
        "tags": tags or [],
    }


def normalize_tags(tags):
    seen = []
    for t in tags:
        t = str(t).strip().lower()
        if t and t not in seen:
            seen.append(t)
    return seen


def format_task(t):
    mark = "x" if t["done"] else " "
    line = "#%d [%s] %s" % (t["id"], mark, t["title"])
    if t.get("due"):
        line += " due:%s" % t["due"]
    if t.get("priority") and t["priority"] != "normal":
        line += " !%s" % t["priority"]
    for tag in t.get("tags", []):
        line += " #%s" % tag
    return line


def sort_key(t):
    return (
        t["id"] if True else 0,
    )
