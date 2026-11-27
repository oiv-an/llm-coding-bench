import json
import os
from typing import Dict


def data_path() -> str:
    """Path to the todo data file (environment variable TODO_FILE or default 'todo.json')."""
    return os.environ.get('TODO_FILE', 'todo.json')


def _ensure_structure(data: dict) -> dict:
    """Гарантирует наличие полей 'tasks', 'history' и 'last_id'.
    Поддерживает старый формат (список задач) и преобразует его.
    """
    if isinstance(data, list):
        # старый формат – просто список задач
        tasks = data
        last_id = max((t.get('id', 0) for t in tasks), default=0)
        return {'tasks': tasks, 'history': [], 'last_id': last_id}
    # уже словарь
    data.setdefault('tasks', [])
    data.setdefault('history', [])
    if 'last_id' not in data:
        data['last_id'] = max((t.get('id', 0) for t in data['tasks']), default=0)
    return data


def load() -> dict:
    path = data_path()
    if not os.path.exists(path):
        return {'tasks': [], 'history': [], 'last_id': 0}
    with open(path, encoding='utf-8') as f:
        raw = json.load(f)
    return _ensure_structure(raw)


def save(data: dict) -> None:
    with open(data_path(), 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def next_id(data: dict) -> int:
    """Возвращает новый уникальный id и обновляет поле last_id в данных."""
    data['last_id'] = data.get('last_id', 0) + 1
    return data['last_id']
