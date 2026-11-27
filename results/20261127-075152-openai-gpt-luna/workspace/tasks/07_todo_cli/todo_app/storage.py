import json
import os
import tempfile


def data_path():
    return os.environ.get("TODO_FILE", "todo.json")


def load():
    path = data_path()
    if not os.path.exists(path):
        return {"tasks": [], "next_id": 1, "history": []}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        data = {"tasks": data}
    data.setdefault("tasks", [])
    max_id = max((t.get("id", 0) for t in data["tasks"]), default=0)
    data["next_id"] = max(data.get("next_id", 1), max_id + 1)
    data.setdefault("history", [])
    data["history"] = data["history"][-10:]
    for task in data["tasks"]:
        task.setdefault("priority", "normal")
        task.setdefault("tags", [])
        task.setdefault("due", None)
        task.setdefault("done", False)
    return data


def save(data):
    path = data_path()
    directory = os.path.dirname(os.path.abspath(path))
    fd, temp_path = tempfile.mkstemp(prefix=".todo-", dir=directory, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(temp_path, path)
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)


def next_id(data):
    task_id = data.get("next_id", max((t["id"] for t in data["tasks"]), default=0) + 1)
    data["next_id"] = task_id + 1
    return task_id
