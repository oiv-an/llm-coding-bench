import json
import os


def data_path():
    return os.environ.get("TODO_FILE", "todo.json")


def load():
    path = data_path()
    if not os.path.exists(path):
        return {"tasks": [], "next_id": 1, "history": []}
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    tasks = data.get("tasks", [])
    for t in tasks:
        t.setdefault("priority", "normal")
        t.setdefault("tags", [])
    if "next_id" not in data:
        data["next_id"] = max((t["id"] for t in tasks), default=0) + 1
    data.setdefault("history", [])
    data["tasks"] = tasks
    return data


def save(data):
    with open(data_path(), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def next_id(data):
    nid = data.get("next_id", 1)
    data["next_id"] = nid + 1
    return nid
