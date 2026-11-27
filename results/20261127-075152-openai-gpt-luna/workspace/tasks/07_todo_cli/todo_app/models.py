from datetime import datetime

PRIORITIES = ["low", "normal", "high"]


def parse_date(s):
    if not isinstance(s, str):
        raise ValueError("invalid date")
    try:
        parsed = datetime.strptime(s, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError("invalid date") from exc
    if parsed.strftime("%Y-%m-%d") != s:
        raise ValueError("invalid date")
    return s


def normalize_tags(tags=None):
    result = []
    for tag in tags or []:
        cleaned = str(tag).strip().lower()
        if cleaned and cleaned not in result:
            result.append(cleaned)
    return result


def make_task(task_id, title, due=None, priority="normal", tags=None):
    title = title.strip()
    if not title:
        raise ValueError("empty title")
    if priority not in PRIORITIES:
        raise ValueError("bad priority")
    return {"id": task_id, "title": title, "done": False, "due": due,
            "priority": priority, "tags": normalize_tags(tags)}


def format_task(t):
    mark = "x" if t.get("done", False) else " "
    line = f"#{t['id']} [{mark}] {t['title']}"
    if t.get("due"):
        line += f" due:{t['due']}"
    if t.get("priority", "normal") != "normal":
        line += f" !{t['priority']}"
    tags = t.get("tags", [])
    if tags:
        line += " " + " ".join(f"#{tag}" for tag in tags)
    return line
