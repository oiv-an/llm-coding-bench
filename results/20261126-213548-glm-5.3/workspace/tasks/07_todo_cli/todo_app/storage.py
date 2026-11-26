import json
import os


def data_path():
    return os.environ.get("TODO_FILE", "todo.json")


def _today():
    import os as _os
    v = _os.environ.get("TODO_TODAY")
    return v


def load():
    path = data_path()
    if not os.path.exists(path):
        return {"tasks": [], "next_id": 1, "history": []}
    with open(path) as f:
        raw = json.load(f)
    # normalize old format
    data = {}
    data["tasks"] = raw.get("tasks", [])
    # ensure priority/tags
    for t in data["tasks"]:
        t.setdefault("priority", "normal")
        t.setdefault("tags", [])
        t.setdefault("due", t.get("due", None))
        t.setdefault("done", False)
        # normalize tags
        from .models import normalize_tags
        t["tags"] = normalize_tags(t.get("tags", []))
    # next_id
    if "next_id" in raw:
        data["next_id"] = raw["next_id"]
    else:
        ids = [t["id"] for t in data["tasks"] if isinstance(t.get("id"), int)]
        data["next_id"] = (max(ids) + 1) if ids else 1
    data["history"] = raw.get("history", [])
    # trim history 10
    data["history"] = data["history"][-10:]
    return data


def save(data):
    data["history"] = data.get("history", [])[-10:]
    with open(data_path(), "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def next_id(data):
    nid = data.get("next_id", 1)
    data["next_id"] = nid + 1
    return nid
