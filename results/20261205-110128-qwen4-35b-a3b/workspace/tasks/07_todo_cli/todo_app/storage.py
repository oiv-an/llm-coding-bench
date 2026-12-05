import json
import os

HISTORY_LIMIT = 10


def data_path():
    return os.environ.get("TODO_FILE", "todo.json")


def load():
    """Load state; always read OLD format tasks and normalize missing fields.

    Returns dict with keys: tasks, next_id (never reused), history (list)."""
    path = data_path()
    if not os.path.exists(path):
        return {"tasks": [], "next_id": 1, "history": []}
    with open(path) as f:
        raw = json.load(f)

    tasks = []
    max_seen = 0
    for t in raw.get("tasks", []):
        task_id = int(t["id"])
        if task_id > max_seen:
            max_seen = task_id
        # old format may lack priority/tags -> defaults; tags lowercased+deduped
        tasks.append({
            "id": task_id,
            "title": t["title"],
            "done": bool(t.get("done", False)),
            "due": t.get("due"),
            "priority": t.get("priority") or "normal",
            "tags": _norm_tags(t.get("tags")),
        })

    stored_next = raw.get("next_id")
    # ids are never reused: next id > every id ever issued (stored value or file max)
    candidates = [max_seen + 1]
    if isinstance(stored_next, int):
        candidates.append(stored_next)
    history = raw.get("history", [])
    return {"tasks": tasks, "next_id": max(candidates), "history": history}


def save(data):
    path = data_path()
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def push_history(data, entry):
    """Append an undo entry (a full tasks snapshot BEFORE the action)."""
    data["history"].append(entry)
    if len(data["history"]) > HISTORY_LIMIT:
        del data["history"][: len(data["history"]) - HISTORY_LIMIT]


def _norm_tags(tags):
    out, seen = [], set()
    for t in tags or []:
        tl = str(t).lower()
        if tl not in seen:
            seen.add(tl)
            out.append(tl)
    return out
