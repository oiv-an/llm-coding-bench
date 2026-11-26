from __future__ import annotations

import re
from datetime import date

PRIORITIES = ("low", "normal", "high")
PRIORITY_ORDER = {"high": 0, "normal": 1, "low": 2}

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_date(s: str) -> str | None:
    if not isinstance(s, str) or not _DATE_RE.match(s):
        return None
    year = int(s[0:4])
    month = int(s[5:7])
    day = int(s[8:10])
    try:
        date(year, month, day)
    except ValueError:
        return None
    return s


def normalize_tags(tags: list[str] | None) -> list[str]:
    if not tags:
        return []
    result: list[str] = []
    seen: set[str] = set()
    for raw in tags:
        tag = raw.strip().lower()
        if not tag or tag in seen:
            continue
        seen.add(tag)
        result.append(tag)
    return result


def normalize_task(raw: dict) -> dict:
    return {
        "id": int(raw["id"]),
        "title": str(raw["title"]),
        "done": bool(raw.get("done", False)),
        "due": raw.get("due") if raw.get("due") else None,
        "priority": raw.get("priority", "normal"),
        "tags": normalize_tags(raw.get("tags")),
    }


def make_task(
    task_id: int,
    title: str,
    due: str | None = None,
    priority: str = "normal",
    tags: list[str] | None = None,
) -> dict:
    return {
        "id": task_id,
        "title": title,
        "done": False,
        "due": due,
        "priority": priority,
        "tags": normalize_tags(tags),
    }


def format_task(t: dict) -> str:
    mark = "x" if t["done"] else " "
    line = f"#{t['id']} [{mark}] {t['title']}"
    if t.get("due"):
        line += f" due:{t['due']}"
    priority = t.get("priority", "normal")
    if priority != "normal":
        line += f" !{priority}"
    for tag in t.get("tags", []):
        line += f" #{tag}"
    return line
