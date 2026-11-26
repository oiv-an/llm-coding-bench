from __future__ import annotations

import json
import os

from .models import normalize_task

MAX_HISTORY = 10


def data_path() -> str:
    return os.environ.get("TODO_FILE") or "todo.json"


def load() -> dict:
    path = data_path()
    if not os.path.exists(path):
        return {"tasks": [], "next_id": 1, "history": []}
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    tasks = [normalize_task(t) for t in raw.get("tasks", [])]
    max_id = max((t["id"] for t in tasks), default=0)
    raw_next = raw.get("next_id")
    if isinstance(raw_next, int) and raw_next > max_id:
        next_task_id = raw_next
    else:
        next_task_id = max_id + 1
    history = list(raw.get("history", []))[-MAX_HISTORY:]
    return {
        "tasks": tasks,
        "next_id": next_task_id,
        "history": history,
    }


def save(data: dict) -> None:
    path = data_path()
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def next_id(data: dict) -> int:
    task_id = data["next_id"]
    data["next_id"] = task_id + 1
    return task_id


def push_history(data: dict, entry: dict) -> None:
    history = data.setdefault("history", [])
    history.append(entry)
    if len(history) > MAX_HISTORY:
        del history[:-MAX_HISTORY]
