import argparse
import copy
import os
import sys
from datetime import date

from . import storage
from .models import PRIORITIES, PRIORITY_ORDER, format_task, make_task, normalize_tags, parse_date


class TodoArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        fail(message)


def fail(msg):
    if not msg.startswith("Error: "):
        msg = f"Error: {msg}"
    print(msg, file=sys.stderr)
    sys.exit(1)


def find(data, task_id):
    for task in data["tasks"]:
        if task["id"] == task_id:
            return task
    return None


def today_value():
    value = os.environ.get("TODO_TODAY")
    if value:
        return value
    return date.today().isoformat()


def take_snapshot(data):
    return copy.deepcopy(data["tasks"])


def push_undo(data, command, task_id):
    data.setdefault("undo", []).append(
        {"command": command, "id": task_id, "tasks": take_snapshot(data)}
    )
    data["undo"] = data["undo"][-storage.MAX_UNDO:]


def check_priority(priority):
    if priority not in PRIORITIES:
        fail("bad priority")
    return priority


def check_due(value):
    try:
        return parse_date(value)
    except ValueError as exc:
        fail(str(exc))


def cmd_add(args):
    data = storage.load()
    title = args.title.strip()
    if not title:
        fail("title is empty")
    due = check_due(args.due) if args.due is not None else None
    priority = check_priority(args.priority)
    task_id = storage.next_id(data)
    task = make_task(task_id, title, due, priority, args.tag or [])
    push_undo(data, "add", task_id)
    data["tasks"].append(task)
    data["next_id"] = task_id + 1
    storage.save(data)
    print(f"Added #{task_id}")


def cmd_list(args):
    data = storage.load()
    tasks = list(data["tasks"])
    if not args.all:
        tasks = [task for task in tasks if not task["done"]]
    if args.tag:
        wanted = args.tag.strip().lower()
        tasks = [task for task in tasks if wanted in task["tags"]]

    if args.sort == "id":
        tasks.sort(key=lambda task: task["id"])
    elif args.sort == "due":
        tasks.sort(
            key=lambda task: (
                task["due"] is None,
                task["due"] or "",
                task["id"],
            )
        )
    elif args.sort == "priority":
        tasks.sort(key=lambda task: (PRIORITY_ORDER[task["priority"]], task["id"]))

    if not tasks:
        print("No tasks")
        return
    for task in tasks:
        print(format_task(task))


def cmd_done(args):
    data = storage.load()
    task = find(data, args.id)
    if task is None:
        fail("no such task")
    if task["done"]:
        print(f"Already done #{args.id}")
        return
    push_undo(data, "done", args.id)
    task["done"] = True
    storage.save(data)
    print(f"Done #{args.id}")


def cmd_rm(args):
    data = storage.load()
    task = find(data, args.id)
    if task is None:
        fail("no such task")
    push_undo(data, "rm", args.id)
    data["tasks"].remove(task)
    storage.save(data)
    print(f"Removed #{args.id}")


def cmd_edit(args):
    if args.title is None and args.due is None and args.priority is None:
        fail("nothing to edit")
    data = storage.load()
    task = find(data, args.id)
    if task is None:
        fail("no such task")

    new_title = None
    new_due = task["due"]
    new_priority = None
    if args.title is not None:
        new_title = args.title.strip()
        if not new_title:
            fail("title is empty")
    if args.due is not None:
        if args.due == "none":
            new_due = None
        else:
            new_due = check_due(args.due)
    if args.priority is not None:
        new_priority = check_priority(args.priority)

    push_undo(data, "edit", args.id)
    if new_title is not None:
        task["title"] = new_title
    if args.due is not None:
        task["due"] = new_due
    if new_priority is not None:
        task["priority"] = new_priority
    storage.save(data)
    print(f"Updated #{args.id}")


def cmd_undo(args):
    data = storage.load()
    history = data.get("undo", [])
    if not history:
        fail("nothing to undo")
    entry = history.pop()
    data["tasks"] = entry["tasks"]
    data["undo"] = history
    storage.save(data)
    print(f"Undone {entry['command']} #{entry['id']}")


def cmd_stats(args):
    data = storage.load()
    today = today_value()
    total = len(data["tasks"])
    done = sum(1 for task in data["tasks"] if task["done"])
    overdue = sum(
        1
        for task in data["tasks"]
        if not task["done"] and task["due"] and task["due"] < today
    )
    print(f"total: {total}")
    print(f"open: {total - done}")
    print(f"done: {done}")
    print(f"overdue: {overdue}")


def main(argv):
    parser = TodoArgumentParser(prog="todo")
    sub = parser.add_subparsers(dest="cmd", required=True)

    add_parser = sub.add_parser("add")
    add_parser.add_argument("title")
    add_parser.add_argument("--due")
    add_parser.add_argument("--priority", default="normal")
    add_parser.add_argument("--tag", action="append")
    add_parser.set_defaults(func=cmd_add)

    list_parser = sub.add_parser("list")
    list_parser.add_argument("--all", action="store_true")
    list_parser.add_argument("--tag")
    list_parser.add_argument("--sort", default="id", choices=["id", "due", "priority"])
    list_parser.set_defaults(func=cmd_list)

    done_parser = sub.add_parser("done")
    done_parser.add_argument("id", type=int)
    done_parser.set_defaults(func=cmd_done)

    rm_parser = sub.add_parser("rm")
    rm_parser.add_argument("id", type=int)
    rm_parser.set_defaults(func=cmd_rm)

    edit_parser = sub.add_parser("edit")
    edit_parser.add_argument("id", type=int)
    edit_parser.add_argument("--title")
    edit_parser.add_argument("--due")
    edit_parser.add_argument("--priority")
    edit_parser.set_defaults(func=cmd_edit)

    undo_parser = sub.add_parser("undo")
    undo_parser.set_defaults(func=cmd_undo)

    stats_parser = sub.add_parser("stats")
    stats_parser.set_defaults(func=cmd_stats)

    args = parser.parse_args(argv)
    try:
        args.func(args)
    except SystemExit:
        raise
    except (OSError, ValueError) as exc:
        fail(str(exc))
