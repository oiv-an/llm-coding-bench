from datetime import datetime

PRIORITIES = ["low", "normal", "high"]


def parse_date(s):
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
    # Ensure defaults for optional fields
    priority = t.get("priority", "normal")
    tags = t.get("tags", [])
    due = t.get("due")
    mark = "x" if t.get("done") else " "
    line = f"#{t.get('id')} [{mark}] {t.get('title', '')}"
    if due:
        line += f" due:{due}"
    if priority != "normal":
        line += f" !{priority}"
    for tag in tags:
        line += f" #{tag}"
    return line
