import json
import os

from .models import normalize_tags

DATA_VERSION = 1
MAX_UNDO = 10


def data_path():
    return os.environ.get("TODO_FILE", "todo.json")


def load():
    path = data_path()
    if not os.path.exists(path):
        return {"tasks": [], "next_id": 1, "undo": []}
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)

    tasks = []
    max_id = 0
    for item in raw.get("tasks", []):
        task = {
            "id": int(item["id"]),
            "title": item.get("title", ""),
            "done": bool(item.get("done", False)),
            "due": item.get("due"),
            "priority": item.get("priority", "normal"),
            "tags": normalize_tags(item.get("tags", [])),
        }
        if task["priority"] not in ("low", "normal", "high"):
            task["priority"] = "normal"
        tasks.append(task)
        max_id = max(max_id, task["id"])

    next_id = raw.get("next_id")
    if not isinstance(next_id, int) or next_id <= max_id:
        next_id = max_id + 1

    undo = raw.get("undo", [])
    if not isinstance(undo, list):
        undo = []
    return {"tasks": tasks, "next_id": next_id, "undo": undo[-MAX_UNDO:]}


def save(data):
    payload = {
        "version": DATA_VERSION,
        "next_id": data["next_id"],
        "tasks": data["tasks"],
        "undo": data.get("undo", [])[-MAX_UNDO:],
    }
    path = data_path()
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def next_id(data):
    return data["next_id"]
