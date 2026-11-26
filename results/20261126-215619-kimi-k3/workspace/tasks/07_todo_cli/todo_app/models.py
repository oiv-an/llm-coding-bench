from datetime import datetime

PRIORITIES = ["low", "normal", "high"]


def parse_date(s):
    try:
        datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        return None
    return s


def make_task(task_id, title, due=None, priority="normal", tags=None):
    seen = set()
    norm_tags = []
    for tag in (tags or []):
        t = tag.lower()
        if t not in seen:
            seen.add(t)
            norm_tags.append(t)
    return {
        "id": task_id,
        "title": title,
        "done": False,
        "due": due,
        "priority": priority,
        "tags": norm_tags,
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
