import json
import os

from .models import normalize_task

HISTORY_LIMIT = 10


def data_path():
    return os.environ.get("TODO_FILE", "todo.json")


def load():
    path = data_path()
    if not os.path.exists(path):
        return {"tasks": [], "next_id": 1, "history": []}
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    tasks = [normalize_task(t) for t in raw.get("tasks", [])]
    max_id = max((t["id"] for t in tasks), default=0)
    # Old format: next id = max id in file + 1. New format keeps a counter so
    # ids are never reused even after rm / undo.
    next_id = max(int(raw.get("next_id", 1)), max_id + 1)
    history = raw.get("history", [])
    return {"tasks": tasks, "next_id": next_id, "history": history}


def save(data):
    with open(data_path(), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def next_id(data):
    return data["next_id"]


def push_history(data, command, task_id, snapshot):
    data["history"].append({"cmd": command, "id": task_id, "tasks": snapshot})
    data["history"] = data["history"][-HISTORY_LIMIT:]
