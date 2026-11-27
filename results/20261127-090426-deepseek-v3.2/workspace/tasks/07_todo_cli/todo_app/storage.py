import json
import os
from copy import deepcopy


def data_path():
    return os.environ.get("TODO_FILE", "todo.json")


def load():
    path = data_path()
    if not os.path.exists(path):
        return {"tasks": [], "next_id": 1, "history": []}
    with open(path) as f:
        raw = json.load(f)
    # миграция старого формата
    if "next_id" not in raw:
        max_id = 0
        for task in raw.get("tasks", []):
            tid = task.get("id", 0)
            if tid > max_id:
                max_id = tid
        raw["next_id"] = max_id + 1
    if "history" not in raw:
        raw["history"] = []
    # обеспечить наличие полей priority и tags в старых задачах
    for task in raw["tasks"]:
        if "priority" not in task:
            task["priority"] = "normal"
        if "tags" not in task:
            task["tags"] = []
        # теги в нижнем регистре, без повторов
        tags = [tag.lower().strip() for tag in task["tags"]]
        seen = set()
        unique_tags = []
        for tag in tags:
            if tag not in seen:
                seen.add(tag)
                unique_tags.append(tag)
        task["tags"] = unique_tags
    return raw


def save(data):
    # обрезаем историю до последних 10 действий
    if len(data["history"]) > 10:
        data["history"] = data["history"][-10:]
    with open(data_path(), "w") as f:
        json.dump(data, f, indent=2)


def next_id(data):
    """Возвращает следующий id и увеличивает счётчик."""
    nid = data["next_id"]
    data["next_id"] = nid + 1
    return nid


def record_history(data, action, task_id, old_state=None):
    """Записать действие в историю."""
    # старый стейт — копия задачи до действия (если есть)
    entry = {
        "action": action,
        "task_id": task_id,
        "old_state": deepcopy(old_state),
        "timestamp": os.times().elapsed   # для порядка, но не обязательно
    }
    data["history"].append(entry)
    save(data)


def pop_last_action(data):
    """Извлечь последнее действие для отмены."""
    if not data["history"]:
        return None
    return data["history"].pop()
