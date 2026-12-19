import copy
import json
import os


def data_path():
    return os.environ.get("TODO_FILE", "todo.json")


def _normalize_task(t):
    task = copy.deepcopy(t)
    task.setdefault("done", False)
    task.setdefault("due", None)
    task.setdefault("priority", "normal")
    task.setdefault("tags", [])
    if not isinstance(task["tags"], list):
        task["tags"] = []
    return task


def load():
    path = data_path()
    if not os.path.exists(path):
        return {"tasks": [], "next_id": 1, "history": []}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        data = {"tasks": []}
    tasks = [_normalize_task(t) for t in data.get("tasks", [])]
    max_id = max((t.get("id", 0) for t in tasks), default=0)
    next_id = data.get("next_id")
    if not isinstance(next_id, int) or next_id <= max_id:
        next_id = max_id + 1
    history = data.get("history")
    if not isinstance(history, list):
        history = []
    return {"tasks": tasks, "next_id": next_id, "history": history}


def save(data):
    with open(data_path(), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def next_id(data):
    return data.get("next_id", 1)


def bump_next_id(data):
    if "next_id" not in data:
        data["next_id"] = max((t.get("id", 0) for t in data.get("tasks", [])), default=0) + 1
    data["next_id"] += 1


def push_history(data, entry):
    history = data.setdefault("history", [])
    history.append(entry)
    del history[:-10]
