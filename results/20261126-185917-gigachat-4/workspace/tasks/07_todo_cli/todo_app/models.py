from datetime import datetime

PRIORITIES = ["low", "normal", "high"]
PRIORITY_ORDER = {"high": 0, "normal": 1, "low": 2}


def parse_date(s):
    if s is None:
        return None
    try:
        datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        return None
    return s


def make_task(task_id, title, due=None, priority="normal", tags=None):
    return {
        "id": task_id,
        "title": title,
        "done": False,
        "due": due,
        "priority": priority,
        "tags": tags or [],
    }


def format_task(t):
    mark = "x" if t["done"] else " "
    line = f"#{t['id']} [{mark}] {t['title']}"
    if t.get("due"):
        line += f" due:{t['due']}"
    if t.get("priority") and t["priority"] != "normal":
        line += f" !{t['priority']}"
    for tag in t.get("tags", []):
        line += f" #{tag}"
    return line
