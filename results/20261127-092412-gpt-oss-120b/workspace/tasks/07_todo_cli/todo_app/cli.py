#!/usr/bin/env python3
import argparse
import sys
import os
from datetime import datetime, date
from typing import List, Dict, Any, Optional

from . import storage
from .models import PRIORITIES, format_task, make_task, parse_date

# ------------------- Helper utilities -------------------

def fail(msg: str) -> None:
    """Выводит сообщение об ошибке в stderr и завершает программу с кодом 1."""
    print(msg, file=sys.stderr)
    sys.exit(1)


def find_task(data: dict, task_id: int) -> Optional[dict]:
    for t in data["tasks"]:
        if t.get("id") == task_id:
            return t
    return None


def today_str() -> str:
    """Возвращает строку текущей даты в формате YYYY-MM-DD или значение из TODO_TODAY."""
    env = os.getenv("TODO_TODAY")
    if env:
        return env
    return datetime.utcnow().date().isoformat()


def validate_date(s: str) -> str:
    if parse_date(s) is None:
        fail("Error: bad date")
    return s


def normalize_tags(tags: Optional[List[str]]) -> List[str]:
    if not tags:
        return []
    seen = set()
    result = []
    for t in tags:
        low = t.lower()
        if low not in seen:
            seen.add(low)
            result.append(low)
    return result

# ------------------- History handling -------------------

def push_history(data: dict, entry: dict) -> None:
    hist = data.setdefault("history", [])
    hist.append(entry)
    # сохраняем только последние 10 действий
    if len(hist) > 10:
        hist.pop(0)

# ------------------- Command implementations -------------------

def cmd_add(args, data):
    title = args.title.strip()
    if not title:
        fail("Error: empty title")
    due = None
    if args.due:
        due = validate_date(args.due)
    if args.priority not in PRIORITIES:
        fail("Error: bad priority")
    tags = normalize_tags(args.tag)
    task_id = storage.next_id(data)
    task = make_task(task_id, title, due, args.priority, tags)
    data["tasks"].append(task)
    push_history(data, {"command": "add", "task_id": task_id})
    storage.save(data)
    print(f"Added #{task_id}")


def cmd_list(args, data):
    tasks = data["tasks"]
    if not args.all:
        tasks = [t for t in tasks if not t.get("done")]
    if args.tag:
        tag_lower = args.tag.lower()
        tasks = [t for t in tasks if tag_lower in [tg.lower() for tg in t.get("tags", [])]]
    # sorting
    if args.sort == "id":
        tasks.sort(key=lambda t: t["id"])
    elif args.sort == "due":
        # задачи без due в конце
        tasks.sort(key=lambda t: (t.get("due") is None, t.get("due")))
    elif args.sort == "priority":
        order = {"high": 0, "normal": 1, "low": 2}
        tasks.sort(key=lambda t: (order.get(t.get("priority", "normal"), 1), t["id"]))
    else:
        fail("Error: bad sort option")
    if not tasks:
        print("No tasks")
        return
    for t in tasks:
        print(format_task(t))


def cmd_done(args, data):
    task = find_task(data, args.id)
    if task is None:
        fail("Error: no such task")
    if task.get("done"):
        print(f"Already done #{args.id}")
        return
    task["done"] = True
    push_history(data, {"command": "done", "task_id": args.id})
    storage.save(data)
    print(f"Done #{args.id}")


def cmd_rm(args, data):
    task = find_task(data, args.id)
    if task is None:
        fail("Error: no such task")
    data["tasks"].remove(task)
    push_history(data, {"command": "rm", "task": task})
    storage.save(data)
    print(f"Removed #{args.id}")


def cmd_edit(args, data):
    if not (args.title or args.due or args.priority):
        fail("Error: nothing to edit")
    task = find_task(data, args.id)
    if task is None:
        fail("Error: no such task")
    # Сохраняем копию для отката
    prev = task.copy()
    if args.title:
        new_title = args.title.strip()
        if not new_title:
            fail("Error: empty title")
        task["title"] = new_title
    if args.due is not None:
        if args.due == "none":
            task["due"] = None
        else:
            task["due"] = validate_date(args.due)
    if args.priority:
        if args.priority not in PRIORITIES:
            fail("Error: bad priority")
        task["priority"] = args.priority
    push_history(data, {"command": "edit", "task_id": args.id, "prev_task": prev})
    storage.save(data)
    print(f"Updated #{args.id}")


def cmd_undo(args, data):
    hist = data.get("history", [])
    if not hist:
        fail("Error: nothing to undo")
    entry = hist.pop()  # последнее действие
    cmd = entry["command"]
    if cmd == "add":
        # удалить задачу по id
        task = find_task(data, entry["task_id"])
        if task:
            data["tasks"].remove(task)
    elif cmd == "done":
        task = find_task(data, entry["task_id"])
        if task:
            task["done"] = False
    elif cmd == "rm":
        # вернуть задачу
        restored = entry["task"]
        data["tasks"].append(restored)
        # поддерживаем порядок по id
        data["tasks"].sort(key=lambda t: t["id"])
    elif cmd == "edit":
        task = find_task(data, entry["task_id"])
        if task:
            task.clear()
            task.update(entry["prev_task"])
    else:
        fail("Error: unknown history entry")
    storage.save(data)
    print(f"Undone {cmd} #{entry.get('task_id', entry.get('task', {}).get('id'))}")


def cmd_stats(args, data):
    tasks = data["tasks"]
    total = len(tasks)
    open_cnt = sum(1 for t in tasks if not t.get("done"))
    done_cnt = total - open_cnt
    today = today_str()
    overdue = 0
    for t in tasks:
        if not t.get("done") and t.get("due"):
            if t["due"] < today:
                overdue += 1
    print(f"total: {total}")
    print(f"open: {open_cnt}")
    print(f"done: {done_cnt}")
    print(f"overdue: {overdue}")

# ------------------- Main entry point -------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="todo")
    sub = p.add_subparsers(dest="cmd", required=True)

    # add
    a = sub.add_parser("add")
    a.add_argument("title")
    a.add_argument("--due")
    a.add_argument("--priority", default="normal")
    a.add_argument("--tag", action="append")
    a.set_defaults(func=lambda args, data: cmd_add(args, data))

    # list
    l = sub.add_parser("list")
    l.add_argument("--all", action="store_true")
    l.add_argument("--tag")
    l.add_argument("--sort", default="id")
    l.set_defaults(func=lambda args, data: cmd_list(args, data))

    # done
    d = sub.add_parser("done")
    d.add_argument("id", type=int)
    d.set_defaults(func=lambda args, data: cmd_done(args, data))

    # rm
    r = sub.add_parser("rm")
    r.add_argument("id", type=int)
    r.set_defaults(func=lambda args, data: cmd_rm(args, data))

    # edit
    e = sub.add_parser("edit")
    e.add_argument("id", type=int)
    e.add_argument("--title")
    e.add_argument("--due")
    e.add_argument("--priority")
    e.set_defaults(func=lambda args, data: cmd_edit(args, data))

    # undo
    u = sub.add_parser("undo")
    u.set_defaults(func=lambda args, data: cmd_undo(args, data))

    # stats
    s = sub.add_parser("stats")
    s.set_defaults(func=lambda args, data: cmd_stats(args, data))

    return p


def main(argv: List[str]):
    parser = build_parser()
    args = parser.parse_args(argv)
    data = storage.load()
    args.func(args, data)

if __name__ == "__main__":
    main(sys.argv[1:])
