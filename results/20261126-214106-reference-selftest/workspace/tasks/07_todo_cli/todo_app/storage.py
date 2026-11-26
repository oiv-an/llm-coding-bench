import json
import os


def data_path():
    return os.environ.get("TODO_FILE", "todo.json")


def load():
    path = data_path()
    if not os.path.exists(path):
        return {"tasks": []}
    with open(path) as f:
        return json.load(f)


def save(data):
    with open(data_path(), "w") as f:
        json.dump(data, f, indent=2)


def next_id(data):
    return len(data["tasks"]) + 1
