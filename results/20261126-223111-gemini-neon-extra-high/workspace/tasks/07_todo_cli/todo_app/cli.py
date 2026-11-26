from __future__ import annotations

import argparse
import copy
import os
import sys
from datetime import date

from . import storage
from .models import (
    PRIORITIES,
    PRIORITY_ORDER,
    format_task,
    make_task,
    normalize_tags,
    normalize_task,
    parse_date,
)

SORT_KEYS = ("id", "due", "priority")


def fail(msg: str) -> None:
    if not msg.startswith("Error: "):
        msg = f"Error: {msg}"
    print(msg, file=sys.stderr)
    sys.exit(1)


class _TodoArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        fail(f"Error: {message}")


def find(data: dict, task_id: int) -> dict | None:
    for t in data["tasks"]:
        if t["id"] == task_id:
            return t
    return None


def cmd_add(args: argparse.Namespace) -> None:
    title = args.title.strip()
    if not title:
        fail("Error: title cannot be empty")

    due = None
    if args.due is not None:
        due = parse_date(args.due)
        if due is None:
            fail(f"Error: invalid date {args.due!r}")

    if args.priority not in PRIORITIES:
        fail(f"Error: invalid priority {args.priority!r}")

    tags = normalize_tags(args.tag)

    data = storage.load()
    task_id = storage.next_id(data)
    task = make_task(task_id, title, due, args.priority, tags)
    data["tasks"].append(task)
    data["tasks"].sort(key=lambda x: x["id"])
    storage.push_history(data, {"cmd": "add", "id": task_id})
    storage.save(data)
    print(f"Added #{task_id}")


def cmd_list(args: argparse.Namespace) -> None:
    if args.sort not in SORT_KEYS:
        fail(f"Error: invalid sort key {args.sort!r}")

    data = storage.load()
    tasks = list(data["tasks"])
    if not args.all:
        tasks = [t for t in tasks if not t["done"]]
    if args.tag is not None:
        needle = args.tag.strip().lower()
        tasks = [t for t in tasks if needle in t["tags"]]

    if args.sort == "due":
        tasks.sort(key=lambda t: (t["due"] is None, t["due"] or "", t["id"]))
    elif args.sort == "priority":
        tasks.sort(key=lambda t: (PRIORITY_ORDER[t["priority"]], t["id"]))
    else:
        tasks.sort(key=lambda t: t["id"])

    if not tasks:
        print("No tasks")
        return

    for t in tasks:
        print(format_task(t))


def cmd_done(args: argparse.Namespace) -> None:
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail(f"Error: task #{args.id} not found")
    if t["done"]:
        print(f"Already done #{args.id}")
        return
    t["done"] = True
    storage.push_history(data, {"cmd": "done", "id": t["id"]})
    storage.save(data)
    print(f"Done #{args.id}")


def cmd_rm(args: argparse.Namespace) -> None:
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail(f"Error: task #{args.id} not found")
    snapshot = copy.deepcopy(t)
    data["tasks"].remove(t)
    storage.push_history(data, {"cmd": "rm", "id": snapshot["id"], "task": snapshot})
    storage.save(data)
    print(f"Removed #{args.id}")


def cmd_edit(args: argparse.Namespace) -> None:
    if args.title is None and args.due is None and args.priority is None:
        fail("Error: nothing to update")

    new_title = None
    if args.title is not None:
        new_title = args.title.strip()
        if not new_title:
            fail("Error: title cannot be empty")

    update_due = False
    new_due = None
    if args.due is not None:
        update_due = True
        if args.due.lower() == "none":
            new_due = None
        else:
            new_due = parse_date(args.due)
            if new_due is None:
                fail(f"Error: invalid date {args.due!r}")

    if args.priority is not None and args.priority not in PRIORITIES:
        fail(f"Error: invalid priority {args.priority!r}")

    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail(f"Error: task #{args.id} not found")

    prev = copy.deepcopy(t)
    if new_title is not None:
        t["title"] = new_title
    if update_due:
        t["due"] = new_due
    if args.priority is not None:
        t["priority"] = args.priority

    storage.push_history(data, {"cmd": "edit", "id": t["id"], "prev": prev})
    storage.save(data)
    print(f"Updated #{args.id}")


def cmd_undo(args: argparse.Namespace) -> None:
    data = storage.load()
    history = data.get("history", [])
    if not history:
        fail("Error: nothing to undo")

    entry = history.pop()
    cmd = entry["cmd"]
    task_id = entry["id"]

    if cmd == "add":
        data["tasks"] = [t for t in data["tasks"] if t["id"] != task_id]
    elif cmd == "done":
        t = find(data, task_id)
        if t is not None:
            t["done"] = False
    elif cmd == "rm":
        restored = normalize_task(entry["task"])
        data["tasks"].append(restored)
        data["tasks"].sort(key=lambda x: x["id"])
    elif cmd == "edit":
        prev = normalize_task(entry["prev"])
        for i, t in enumerate(data["tasks"]):
            if t["id"] == task_id:
                data["tasks"][i] = prev
                break
        else:
            data["tasks"].append(prev)
            data["tasks"].sort(key=lambda x: x["id"])
    else:
        fail(f"Error: unknown history command {cmd!r}")

    storage.save(data)
    print(f"Undone {cmd} #{task_id}")


def cmd_stats(args: argparse.Namespace) -> None:
    env_today = os.environ.get("TODO_TODAY")
    if env_today:
        today = parse_date(env_today)
        if today is None:
            fail(f"Error: invalid TODO_TODAY {env_today!r}")
    else:
        today = date.today().isoformat()

    data = storage.load()
    tasks = data["tasks"]
    total = len(tasks)
    done_count = sum(1 for t in tasks if t["done"])
    open_count = total - done_count
    overdue_count = sum(
        1
        for t in tasks
        if not t["done"] and t["due"] is not None and t["due"] < today
    )
    print(f"total: {total}")
    print(f"open: {open_count}")
    print(f"done: {done_count}")
    print(f"overdue: {overdue_count}")


def main(argv: list[str]) -> None:
    p = _TodoArgumentParser(prog="todo")
    sub = p.add_subparsers(
        dest="cmd", required=True, parser_class=_TodoArgumentParser
    )

    a = sub.add_parser("add")
    a.add_argument("title")
    a.add_argument("--due")
    a.add_argument("--priority", default="normal")
    a.add_argument("--tag", action="append")
    a.set_defaults(func=cmd_add)

    l = sub.add_parser("list")
    l.add_argument("--all", action="store_true")
    l.add_argument("--tag")
    l.add_argument("--sort", default="id")
    l.set_defaults(func=cmd_list)

    d = sub.add_parser("done")
    d.add_argument("id", type=int)
    d.set_defaults(func=cmd_done)

    r = sub.add_parser("rm")
    r.add_argument("id", type=int)
    r.set_defaults(func=cmd_rm)

    e = sub.add_parser("edit")
    e.add_argument("id", type=int)
    e.add_argument("--title")
    e.add_argument("--due")
    e.add_argument("--priority")
    e.set_defaults(func=cmd_edit)

    u = sub.add_parser("undo")
    u.set_defaults(func=cmd_undo)

    s = sub.add_parser("stats")
    s.set_defaults(func=cmd_stats)

    args = p.parse_args(argv)
    args.func(args)
