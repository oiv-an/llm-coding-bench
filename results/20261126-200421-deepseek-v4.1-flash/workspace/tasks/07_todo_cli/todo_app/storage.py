import json
import os
import copy


def data_path():
    return os.environ.get("TODO_FILE", "todo.json")


def _normalize_task(t):
    if "priority" not in t:
        t["priority"] = "normal"
    if "tags" not in t:
        t["tags"] = []
    # lower tags, unique
    seen = set()
    out = []
    for tag in t["tags"]:
        low = str(tag).lower()
        if low not in seen:
            seen.add(low)
            out.append(low)
    t["tags"] = out
    t["title"] = str(t.get("title", "")).strip() if False else t.get("title", "")
    if t.get("title") is None:
        t["title"] = ""
    return t


def load():
    path = data_path()
    if not os.path.exists(path):
        return {"tasks": [], "next_id": 1, "history": []}
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    if isinstance(raw, list):
        raw = {"tasks": raw}
    data = {
        "tasks": [ _normalize_task(t) for t in raw.get("tasks", []) ],
        "next_id": raw.get("next_id"),
        "history": raw.get("history", []),
    }
    if data["next_id"] is None:
        ids = [t["id"] for t in data["tasks"]]
        data["next_id"] = (max(ids) if ids else 0) + 1
    # ensure history list
    if not isinstance(data["history"], list):
        data["history"] = []
    return data


def save(data):
    path = data_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def next_id(data):
    nid = data.get("next_id", 1)
    data["next_id"] = nid + 1
    # update to max
    ids = [t["id"] for t in data["tasks"]]
    if ids:
        data["next_id"] = max(data["next_id"], max(ids) + 1)
    return nid


def snapshot(data):
    return copy.deepcopy({"tasks": data["tasks"], "next_id": data["next_id"]})


def push_history(data, cmd, task_id, snap):
    h = data.setdefault("history", [])
    h.append({"cmd": cmd, "id": task_id, "snapshot": snap})
    if len(h) > 10:
        h.pop(0)


def pop_history(data):
    h = data.get("history", [])
    if not h:
        return None
    return h.pop()
