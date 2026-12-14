from datetime import datetime


PRIORITIES = ["low", "normal", "high"]


def parse_date(s):
    try:
        datetime.strptime(s, "%Y-%m-%d")
        return s
    except ValueError:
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
