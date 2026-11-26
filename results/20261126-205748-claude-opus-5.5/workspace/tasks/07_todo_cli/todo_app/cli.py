import argparse
import copy
import os
import sys
from datetime import date

from . import storage
from .models import (
    PRIORITY_RANK,
    TodoError,
    format_task,
    make_task,
    normalize_tags,
    parse_date,
    parse_priority,
    parse_title,
)


class _Parser(argparse.ArgumentParser):
    """argparse that reports usage errors as 'Error: ...' with exit code 1."""

    def error(self, message):
        raise TodoError(message)


def today():
    s = os.environ.get("TODO_TODAY")
    if s:
        return parse_date(s.strip())
    return date.today().isoformat()


def find(data, task_id):
    for t in data["tasks"]:
        if t["id"] == task_id:
            return t
    return None


def get_task(data, task_id):
    t = find(data, task_id)
    if t is None:
        raise TodoError(f"no such task #{task_id}")
    return t


def record(data, cmd, task_id):
    """Push the pre-change snapshot of tasks to the undo history."""
    data["history"].append({
        "cmd": cmd,
        "id": task_id,
        "tasks": copy.deepcopy(data["tasks"]),
    })
    data["history"] = data["history"][-storage.HISTORY_LIMIT:]


def cmd_add(args):
    title = parse_title(args.title)
    due = parse_date(args.due) if args.due is not None else None
    priority = parse_priority(args.priority)
    tags = normalize_tags(args.tag)
    data = storage.load()
    task_id = storage.next_id(data)
    record(data, "add", task_id)
    data["tasks"].append(make_task(task_id, title, due, priority, tags))
    data["tasks"].sort(key=lambda t: t["id"])
    storage.save(data)
    print(f"Added #{task_id}")


def cmd_list(args):
    if args.sort not in ("id", "due", "priority"):
        raise TodoError(f"invalid sort: {args.sort!r} (expected id, due or priority)")
    data = storage.load()
    tasks = data["tasks"]
    if not args.all:
        tasks = [t for t in tasks if not t["done"]]
    if args.tag is not None:
        tag = args.tag.strip().lower()
        if tag.startswith("#"):
            tag = tag[1:]
        tasks = [t for t in tasks if tag in t["tags"]]
    if args.sort == "due":
        tasks = sorted(tasks, key=lambda t: (t["due"] is None, t["due"] or "", t["id"]))
    elif args.sort == "priority":
        tasks = sorted(tasks, key=lambda t: (PRIORITY_RANK[t["priority"]], t["id"]))
    else:
        tasks = sorted(tasks, key=lambda t: t["id"])
    if not tasks:
        print("No tasks")
        return
    for t in tasks:
        print(format_task(t))


def cmd_done(args):
    data = storage.load()
    t = get_task(data, args.id)
    if t["done"]:
        print(f"Already done #{args.id}")
        return
    record(data, "done", args.id)
    t["done"] = True
    storage.save(data)
    print(f"Done #{args.id}")


def cmd_rm(args):
    data = storage.load()
    t = get_task(data, args.id)
    record(data, "rm", args.id)
    data["tasks"].remove(t)
    storage.save(data)
    print(f"Removed #{args.id}")


def cmd_edit(args):
    if args.title is None and args.due is None and args.priority is None:
        raise TodoError("nothing to edit: use --title, --due or --priority")
    changes = {}
    if args.title is not None:
        changes["title"] = parse_title(args.title)
    if args.due is not None:
        changes["due"] = None if args.due.strip().lower() == "none" else parse_date(args.due)
    if args.priority is not None:
        changes["priority"] = parse_priority(args.priority)
    data = storage.load()
    t = get_task(data, args.id)
    record(data, "edit", args.id)
    t.update(changes)
    storage.save(data)
    print(f"Updated #{args.id}")


def cmd_undo(args):
    data = storage.load()
    if not data["history"]:
        raise TodoError("nothing to undo")
    entry = data["history"].pop()
    data["tasks"] = sorted(entry["tasks"], key=lambda t: t["id"])
    storage.save(data)
    print(f"Undone {entry['cmd']} #{entry['id']}")


def cmd_stats(args):
    data = storage.load()
    tasks = data["tasks"]
    now = today()
    done = sum(1 for t in tasks if t["done"])
    overdue = sum(1 for t in tasks if not t["done"] and t["due"] and t["due"] < now)
    print(f"total: {len(tasks)}")
    print(f"open: {len(tasks) - done}")
    print(f"done: {done}")
    print(f"overdue: {overdue}")


def _task_id(s):
    try:
        v = int(s)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid task id: {s!r}")
    return v


def build_parser():
    p = _Parser(prog="todo")
    sub = p.add_subparsers(dest="cmd", required=True, parser_class=_Parser)

    a = sub.add_parser("add")
    a.add_argument("title")
    a.add_argument("--due")
    a.add_argument("--priority", default="normal")
    a.add_argument("--tag", action="append", default=[])
    a.set_defaults(func=cmd_add)

    ls = sub.add_parser("list")
    ls.add_argument("--all", action="store_true")
    ls.add_argument("--tag")
    ls.add_argument("--sort", default="id")
    ls.set_defaults(func=cmd_list)

    d = sub.add_parser("done")
    d.add_argument("id", type=_task_id)
    d.set_defaults(func=cmd_done)

    r = sub.add_parser("rm")
    r.add_argument("id", type=_task_id)
    r.set_defaults(func=cmd_rm)

    e = sub.add_parser("edit")
    e.add_argument("id", type=_task_id)
    e.add_argument("--title")
    e.add_argument("--due")
    e.add_argument("--priority")
    e.set_defaults(func=cmd_edit)

    u = sub.add_parser("undo")
    u.set_defaults(func=cmd_undo)

    s = sub.add_parser("stats")
    s.set_defaults(func=cmd_stats)
    return p


def main(argv):
    try:
        args = build_parser().parse_args(argv)
        args.func(args)
    except TodoError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    sys.exit(0)
