from datetime import date, datetime

PRIORITIES = ["low", "normal", "high"]


def parse_date(s):
    """Strictly validate YYYY-MM-DD and that the date really exists.

    Returns the string or raises ValueError (including 2026-02-30)."""
    dt = datetime.strptime(s, "%Y-%m-%d")  # raises on bad format / impossible day
    return s


def normalize_tags(tags):
    """Lowercase, no duplicates, order of first appearance."""
    out = []
    seen = set()
    for t in tags or []:
        tl = t.lower()
        if tl not in seen:
            seen.add(tl)
            out.append(tl)
    return out


def today_str():
    """'Сегодня' = $TODO_TODAY (YYYY-MM-DD, must be valid) else real date."""
    import os
    v = os.environ.get("TODO_TODAY")
    if v is None or v == "":
        return date.today().isoformat()
    parse_date(v)  # raises ValueError on invalid -> caller turns into Error:
    return v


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
    if t["priority"] != "normal":
        line += f" !{t['priority']}"
    for tag in t.get("tags", []):
        line += f" #{tag}"
    return line
