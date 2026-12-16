import copy
import json
import os


def data_path():
    return os.environ.get("TODO_FILE", "todo.json")


def _normalize_task(raw):
    task = {
        "id": int(raw["id"]),
        "title": str(raw.get("title", "")),
        "done": bool(raw.get("done", False)),
        "due": raw.get("due") if raw.get("due") else None,
        "priority": raw.get("priority") or "normal",
        "tags": [],
    }
    if task["priority"] not in ("low", "normal", "high"):
        task["priority"] = "normal"
    seen = set()
    for tag in raw.get("tags") or []:
        value = str(tag).strip().lower()
        if value and value not in seen:
            seen.add(value)
            task["tags"].append(value)
    return task


def _normalize(data):
    if isinstance(data, list):
        data = {"tasks": data}
    if not isinstance(data, dict):
        data = {}
    tasks = data.get("tasks") or []
    data["tasks"] = [_normalize_task(t) for t in tasks]
    data["tasks"].sort(key=lambda t: t["id"])
    max_id = max((t["id"] for t in data["tasks"]), default=0)
    next_id = data.get("next_id")
    if not isinstance(next_id, int) or next_id <= max_id:
        next_id = max_id + 1
    data["next_id"] = next_id
    history = data.get("history")
    if not isinstance(history, list):
        history = []
    data["history"] = history[-10:]
    return data


def load():
    path = data_path()
    if not os.path.exists(path):
        return {"tasks": [], "next_id": 1, "history": []}
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return _normalize(data)


def save(data):
    path = data_path()
    data["history"] = data.get("history", [])[-10:]
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def next_id(data):
    max_id = max((t["id"] for t in data["tasks"]), default=0)
    candidate = max(data.get("next_id", 1), max_id + 1)
    data["next_id"] = candidate + 1
    return candidate


def snapshot(data):
    return copy.deepcopy({"tasks": data["tasks"], "next_id": data["next_id"]})


def push_history(data, command, task_id, snapshot_state):
    data.setdefault("history", []).append({
        "command": command,
        "id": task_id,
        "state": snapshot_state,
    })
    data["history"] = data["history"][-10:]
