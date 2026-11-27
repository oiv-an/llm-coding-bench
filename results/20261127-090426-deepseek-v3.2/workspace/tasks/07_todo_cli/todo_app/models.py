from datetime import datetime
import os

PRIORITIES = ["low", "normal", "high"]


def parse_date(s):
    """Преобразует строку в дату YYYY-MM-DD, возвращает строку или None если некорректно."""
    try:
        # Проверяем, что дата существует
        dt = datetime.strptime(s, "%Y-%m-%d")
        # Проверяем, что строка совпадает с разобранной (исключает лишние символы)
        if dt.strftime("%Y-%m-%d") != s:
            return None
        return s
    except ValueError:
        return None


def today():
    """Возвращает сегодняшнюю дату в формате YYYY-MM-DD."""
    iso = os.environ.get("TODO_TODAY")
    if iso:
        # проверим корректность
        if parse_date(iso):
            return iso
    return datetime.now().strftime("%Y-%m-%d")


def normalize_tags(tags):
    """Нормализация списка тегов: нижний регистр, уникальность, сохранение порядка."""
    seen = set()
    result = []
    for tag in tags:
        if tag is None:
            continue
        t = tag.lower().strip()
        if t and t not in seen:
            seen.add(t)
            result.append(t)
    return result


def make_task(task_id, title, due=None, priority="normal", tags=None):
    """Создать задачу с валидацией."""
    title = title.strip()
    if not title:
        raise ValueError("Пустой заголовок")
    if priority not in PRIORITIES:
        raise ValueError("Недопустимый приоритет")
    if due is not None:
        if due == "none":
            due = None
        elif parse_date(due) is None:
            raise ValueError("Некорректная дата")
    tags = normalize_tags(tags) if tags else []
    return {
        "id": task_id,
        "title": title,
        "done": False,
        "due": due,
        "priority": priority,
        "tags": tags,
    }


def format_task(t):
    mark = "x" if t["done"] else " "
    line = f"#{t['id']} [{mark}] {t['title']}"
    if t.get("due"):
        line += f" due:{t['due']}"
    if t["priority"] != "normal":
        line += f" !{t['priority']}"
    for tag in t["tags"]:
        line += f" #{tag}"
    return line


def compare_for_sort(task, key):
    """Компаратор для сортировки."""
    if key == "due":
        # задачи без даты идут в конце
        due = task.get("due")
        if due is None:
            return (1, "")  # больший ключ
        return (0, due)
    elif key == "priority":
        # порядок: high, normal, low
        order = {"high": 0, "normal": 1, "low": 2}
        return (order.get(task["priority"], 3), task["id"])
    else:  # id
        return (task["id"],)


def filter_by_tag(tasks, tag):
    """Фильтрация задач по тегу (без учёта регистра)."""
    tag_lower = tag.lower()
    return [t for t in tasks if tag_lower in [tg.lower() for tg in t["tags"]]]


def is_overdue(task, today_date):
    """Просрочена ли задача (не завершена, дата меньше сегодня)."""
    if task["done"]:
        return False
    due = task.get("due")
    if due is None:
        return False
    return due < today_date
