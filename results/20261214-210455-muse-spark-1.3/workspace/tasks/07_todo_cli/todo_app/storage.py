import json
import os


def data_path():
    return os.environ.get("TODO_FILE", "todo.json")


def load():
    path = data_path()
    if not os.path.exists(path):
        return {"tasks": [], "max_id": 0, "undo": []}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        return {"tasks": [], "max_id": 0, "undo": []}
    # migrate old format
    for t in data.get("tasks", []):
        t.setdefault("priority", "normal")
        t.setdefault("tags", [])
        t.setdefault("done", False)
        t.setdefault("due", None)
        t.setdefault("title", "")
    if "max_id" not in data:
        data["max_id"] = max((t["id"] for t in data.get("tasks", [])), default=0)
    if "undo" not in data:
        data["undo"] = []
    return data


def save(data):
    path = data_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def next_id(data):
    return data["max_id"] + 1
