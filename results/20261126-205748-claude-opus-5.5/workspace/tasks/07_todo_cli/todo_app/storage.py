import json
import os
import tempfile

from .models import TodoError, normalize_task

HISTORY_LIMIT = 10
FORMAT_VERSION = 2


def data_path():
    return os.environ.get("TODO_FILE") or "todo.json"


def load():
    """Load data from the current or the old file format.

    Returns {"next_id": int, "tasks": [...], "history": [...]}.
    """
    path = data_path()
    if not os.path.exists(path):
        return {"next_id": 1, "tasks": [], "history": []}
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError) as e:
        raise TodoError(f"cannot read data file {path}: {e}")

    if isinstance(raw, list):  # very old: bare list of tasks
        raw = {"tasks": raw}
    if not isinstance(raw, dict):
        raise TodoError(f"bad data file format: {path}")

    try:
        tasks = [normalize_task(t) for t in raw.get("tasks") or []]
    except (KeyError, TypeError, ValueError) as e:
        raise TodoError(f"bad task in data file {path}: {e}")
    tasks.sort(key=lambda t: t["id"])

    max_id = max((t["id"] for t in tasks), default=0)
    history = raw.get("history") or []
    for h in history:
        for t in h.get("tasks", []):
            max_id = max(max_id, int(t.get("id", 0)))
    next_id = raw.get("next_id")
    if not isinstance(next_id, int) or next_id <= max_id:
        next_id = max(next_id if isinstance(next_id, int) else 0, max_id + 1)

    return {"next_id": next_id, "tasks": tasks, "history": history[-HISTORY_LIMIT:]}


def save(data):
    path = data_path()
    out = {
        "version": FORMAT_VERSION,
        "next_id": data["next_id"],
        "tasks": data["tasks"],
        "history": data["history"][-HISTORY_LIMIT:],
    }
    directory = os.path.dirname(os.path.abspath(path))
    try:
        fd, tmp = tempfile.mkstemp(prefix=".todo-", suffix=".tmp", dir=directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(out, f, ensure_ascii=False, indent=2)
                f.write("\n")
            os.replace(tmp, path)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
    except OSError as e:
        raise TodoError(f"cannot write data file {path}: {e}")


def next_id(data):
    nid = data["next_id"]
    data["next_id"] = nid + 1
    return nid
