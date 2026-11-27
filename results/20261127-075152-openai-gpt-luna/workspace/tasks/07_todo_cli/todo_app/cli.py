import argparse
import copy
import os
import sys
from datetime import date

from . import storage
from .models import PRIORITIES, format_task, make_task, normalize_tags, parse_date


class UserError(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UserError(message)


def find(data, task_id):
    return next((task for task in data["tasks"] if task["id"] == task_id), None)


def _record(data, command, task_id, before):
    history = data.setdefault("history", [])
    history.append({"command": command, "id": task_id, "before": before})
    data["history"] = history[-10:]


def _today():
    value = os.environ.get("TODO_TODAY")
    if value is None:
        return date.today()
    try:
        return date.fromisoformat(parse_date(value))
    except ValueError as exc:
        raise UserError("Error: invalid TODO_TODAY") from exc


def cmd_add(args):
    data = storage.load()
    try:
        due = parse_date(args.due) if args.due is not None else None
        task = make_task(storage.next_id(data), args.title, due, args.priority, args.tag)
    except ValueError as exc:
        raise UserError(f"Error: {exc}") from exc
    before = copy.deepcopy(data["tasks"])
    data["tasks"].append(task)
    _record(data, "add", task["id"], before)
    storage.save(data)
    print(f"Added #{task['id']}")


def cmd_list(args):
    tasks = storage.load()["tasks"]
    if not args.all:
        tasks = [task for task in tasks if not task["done"]]
    if args.tag:
        tag = args.tag.strip().lower()
        tasks = [task for task in tasks if tag in [value.lower() for value in task.get("tags", [])]]
    if args.sort == "due":
        tasks = sorted(tasks, key=lambda task: (task.get("due") is None, task.get("due") or "", task["id"]))
    elif args.sort == "priority":
        order = {"high": 0, "normal": 1, "low": 2}
        tasks = sorted(tasks, key=lambda task: (order[task.get("priority", "normal")], task["id"]))
    else:
        tasks = sorted(tasks, key=lambda task: task["id"])
    if not tasks:
        print("No tasks")
    else:
        for task in tasks:
            print(format_task(task))


def cmd_done(args):
    data = storage.load()
    task = find(data, args.id)
    if task is None:
        raise UserError("Error: no such task")
    if task["done"]:
        print(f"Already done #{args.id}")
        return
    before = copy.deepcopy(data["tasks"])
    task["done"] = True
    _record(data, "done", args.id, before)
    storage.save(data)
    print(f"Done #{args.id}")


def cmd_rm(args):
    data = storage.load()
    task = find(data, args.id)
    if task is None:
        raise UserError("Error: no such task")
    before = copy.deepcopy(data["tasks"])
    data["tasks"].remove(task)
    _record(data, "rm", args.id, before)
    storage.save(data)
    print(f"Removed #{args.id}")


def cmd_edit(args):
    if args.title is None and args.due is None and args.priority is None:
        raise UserError("Error: edit requires at least one field")
    data = storage.load()
    task = find(data, args.id)
    if task is None:
        raise UserError("Error: no such task")
    changes = {}
    if args.title is not None:
        title = args.title.strip()
        if not title:
            raise UserError("Error: empty title")
        changes["title"] = title
    if args.due is not None:
        if args.due == "none":
            changes["due"] = None
        else:
            try:
                changes["due"] = parse_date(args.due)
            except ValueError as exc:
                raise UserError("Error: invalid date") from exc
    if args.priority is not None:
        if args.priority not in PRIORITIES:
            raise UserError("Error: bad priority")
        changes["priority"] = args.priority
    before = copy.deepcopy(data["tasks"])
    task.update(changes)
    _record(data, "edit", args.id, before)
    storage.save(data)
    print(f"Updated #{args.id}")


def cmd_undo(args):
    data = storage.load()
    history = data.get("history", [])
    if not history:
        raise UserError("Error: nothing to undo")
    action = history.pop()
    data["tasks"] = action["before"]
    storage.save(data)
    print(f"Undone {action['command']} #{action['id']}")


def cmd_stats(args):
    tasks = storage.load()["tasks"]
    today = _today()
    overdue = sum(1 for task in tasks if not task["done"] and task.get("due") and date.fromisoformat(task["due"]) < today)
    done = sum(1 for task in tasks if task["done"])
    print(f"total: {len(tasks)}")
    print(f"open: {len(tasks) - done}")
    print(f"done: {done}")
    print(f"overdue: {overdue}")


def main(argv):
    parser = Parser(prog="todo")
    sub = parser.add_subparsers(dest="cmd", required=True, parser_class=Parser)

    add = sub.add_parser("add")
    add.add_argument("title")
    add.add_argument("--due")
    add.add_argument("--priority", default="normal")
    add.add_argument("--tag", action="append")
    add.set_defaults(func=cmd_add)

    listing = sub.add_parser("list")
    listing.add_argument("--all", action="store_true")
    listing.add_argument("--tag")
    listing.add_argument("--sort", choices=("id", "due", "priority"), default="id")
    listing.set_defaults(func=cmd_list)

    done = sub.add_parser("done")
    done.add_argument("id", type=int)
    done.set_defaults(func=cmd_done)

    remove = sub.add_parser("rm")
    remove.add_argument("id", type=int)
    remove.set_defaults(func=cmd_rm)

    edit = sub.add_parser("edit")
    edit.add_argument("id", type=int)
    edit.add_argument("--title")
    edit.add_argument("--due")
    edit.add_argument("--priority")
    edit.set_defaults(func=cmd_edit)

    undo = sub.add_parser("undo")
    undo.set_defaults(func=cmd_undo)

    stats = sub.add_parser("stats")
    stats.set_defaults(func=cmd_stats)

    try:
        args = parser.parse_args(argv)
        args.func(args)
    except UserError as exc:
        message = str(exc)
        print(message if message.startswith("Error: ") else f"Error: {message}", file=sys.stderr)
        raise SystemExit(1)
