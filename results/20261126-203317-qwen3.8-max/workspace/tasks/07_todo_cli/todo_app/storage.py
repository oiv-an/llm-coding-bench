import copy
import json
import os

MAX_UNDO = 10


def data_path():
    return os.environ.get("TODO_FILE", "todo.json")


def _normalize_task(t):
    t = dict(t)
    t.setdefault("priority", "normal")
    t.setdefault("tags", [])
    t["tags"] = list(dict.fromkeys(str(x).strip().lower() for x in t["tags"] if str(x).strip() != ""))
    # normalize id
    t["id"] = int(t["id"])
    return t


def _normalize_data(data):
    if not isinstance(data, dict):
        data = {}
    tasks = data.get("tasks", [])
    tasks = [_normalize_task(t) for t in tasks]
    # max id
    max_id = 0
    if tasks:
        max_id = max(t["id"] for t in tasks)
    # next_id: prefer stored, else max+1
    next_id = data.get("next_id")
    if next_id is None:
        next_id = max_id + 1 if tasks else 1
    else:
        next_id = max(int(next_id), max_id + 1)
    undo = data.get("undo_stack", [])
    undo = list(undo)[-MAX_UNDO:]
    # normalize undo snapshots
    norm_undo = []
    for u in undo:
        try:
            cmd = u["cmd"]
            tid = int(u["id"])
            snap = [_normalize_task(x) for x in u["snapshot"]]
            norm_undo.append({"cmd": cmd, "id": tid, "snapshot": snap})
        except Exception:
            continue
    return {"tasks": tasks, "next_id": next_id, "undo_stack": norm_undo}


def load():
    path = data_path()
    if not os.path.exists(path):
        return {"tasks": [], "next_id": 1, "undo_stack": []}
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    return _normalize_data(raw)


def save(data):
    path = data_path()
    out = {
        "tasks": data["tasks"],
        "next_id": data["next_id"],
        "undo_stack": data.get("undo_stack", []),
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
        f.write("\n")


def next_id(data):
    nid = data["next_id"]
    data["next_id"] = nid + 1
    return nid


def push_undo(data, cmd, tid, snapshot):
    stack = data.setdefault("undo_stack", [])
    stack.append({"cmd": cmd, "id": tid, "snapshot": copy.deepcopy(snapshot)})
    if len(stack) > MAX_UNDO:
        del stack[:-MAX_UNDO]  # keep last 10? actually oldest removed
        # keep last 10
        data["undo_stack"] = stack[-MAX_UNDO:]


def pop_undo(data):
    stack = data.get("undo_stack", [])
    if not stack:
        return None
    return stack.pop()
