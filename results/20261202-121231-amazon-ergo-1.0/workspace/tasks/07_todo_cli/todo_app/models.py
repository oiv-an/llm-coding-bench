from datetime import datetime

PRIORITIES = ["low", "normal", "high"]
PRIORITY_ORDER = {"high": 0, "normal": 1, "low": 2}


def parse_date(s):
    if not isinstance(s, str):
        raise ValueError("date must be YYYY-MM-DD")
    try:
        parsed = datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        raise ValueError(f"invalid date: {s}") from None
    if parsed.strftime("%Y-%m-%d") != s:
        raise ValueError(f"invalid date: {s}")
    return s


def normalize_tags(tags):
    result = []
    seen = set()
    for tag in tags or []:
        value = str(tag).strip().lower()
        if not value or value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result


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
    if t.get("priority", "normal") != "normal":
        line += f" !{t['priority']}"
    for tag in t.get("tags", []):
        line += f" #{tag}"
    return line
