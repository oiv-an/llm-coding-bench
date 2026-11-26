from datetime import datetime

PRIORITIES = ["low", "normal", "high"]
PRIORITY_RANK = {"high": 0, "normal": 1, "low": 2}


def parse_date(s):
    if not isinstance(s, str):
        return None
    try:
        datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        return None
    return s


def normalize_tags(tags):
    if not tags:
        return []
    out = []
    seen = set()
    for t in tags:
        t2 = str(t).strip().lower()
        if t2 == "":
            continue
        if t2 in seen:
            continue
        seen.add(t2)
        out.append(t2)
    return out


def make_task(task_id, title, due=None, priority="normal", tags=None):
    return {
        "id": task_id,
        "title": title,
        "done": False,
        "due": due,
        "priority": priority,
        "tags": normalize_tags(tags or []),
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
