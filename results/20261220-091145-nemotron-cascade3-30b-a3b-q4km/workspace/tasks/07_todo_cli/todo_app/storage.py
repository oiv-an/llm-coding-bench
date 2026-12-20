import json
import os


def data_path():
    return os.environ.get("TODO_FILE", "todo.json")


def history_path():
    return os.environ.get("TODO_HISTORY", os.path.join(os.path.dirname(data_path()), ".todo_history.json"))


def load():
    path = data_path()
    if not os.path.exists(path):
        return {"tasks": []}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
        return {"tasks": []}
    for t in data["tasks"]:
        t.setdefault("done", False)
        t.setdefault("due", None)
        t.setdefault("priority", "normal")
        t.setdefault("tags", [])
        t.setdefault("title", "")
    return data


def save(data):
    with open(data_path(), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def next_id(data):
    ids = [t.get("id", 0) for t in data["tasks"] if isinstance(t.get("id"), int)]
    return (max(ids) if ids else 0) + 1


def load_history():
    path = history_path()
    try:
        with open(path, encoding="utf-8") as f:
            hist = json.load(f)
        if isinstance(hist, list):
            return hist
    except (OSError, ValueError):
        pass
    return []


def save_history(hist):
    try:
        os.makedirs(os.path.dirname(history_path()) or ".", exist_ok=True)
    except OSError:
        pass
    with open(history_path(), "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False)


def last_id(data):
    ids = [t.get("id", 0) for t in data["tasks"] if isinstance(t.get("id"), int)]
    return max(ids) if ids else 0
