import argparse
import copy
import sys

from . import storage
from .models import PRIORITIES, PRIORITY_RANK, format_task, make_task, normalize_tags, parse_date, today


class AppError(Exception):
    pass


def fail(msg):
    print(msg if msg.startswith("Error: ") else f"Error: {msg}", file=sys.stderr)
    sys.exit(1)


def find(data, task_id):
    for t in data["tasks"]:
        if t["id"] == task_id:
            return t
    return None


def _record(data, command, task_id):
    storage.push_history(data, {"cmd": command, "id": task_id, "tasks": copy.deepcopy(data["tasks"])})


def cmd_add(args):
    title = args.title.strip()
    if not title:
        raise AppError("empty title")
    due = None
    if args.due is not None:
        due = parse_date(args.due)
        if due is None:
            raise AppError(f"bad date: {args.due}")
    if args.priority not in PRIORITIES:
        raise AppError("bad priority")
    data = storage.load()
    task_id = storage.next_id(data)
    task = make_task(task_id, title, due, args.priority, args.tag or [])
    data["tasks"].append(task)
    storage.bump_next_id(data)
    _record(data, "add", task_id)
    storage.save(data)
    print(f"Added #{task_id}")


def cmd_list(args):
    if args.sort not in ("id", "due", "priority"):
        raise AppError("bad sort")
    data = storage.load()
    tasks = list(data["tasks"])
    if not args.all:
        tasks = [t for t in tasks if not t.get("done")]
    if args.tag is not None:
        wanted = args.tag.lower()
        tasks = [t for t in tasks if wanted in [tag.lower() for tag in t.get("tags", [])]]
    if args.sort == "due":
        tasks.sort(key=lambda t: (t.get("due") is None, t.get("due") or "", t["id"]))
    elif args.sort == "priority":
        tasks.sort(key=lambda t: (PRIORITY_RANK.get(t.get("priority", "normal"), 1), t["id"]))
    else:
        tasks.sort(key=lambda t: t["id"])
    if not tasks:
        print("No tasks")
        return
    for t in tasks:
        print(format_task(t))


def cmd_done(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        raise AppError("no such task")
    if t.get("done"):
        print(f"Already done #{args.id}")
        return
    _record(data, "done", args.id)
    t["done"] = True
    storage.save(data)
    print(f"Done #{args.id}")


def cmd_rm(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        raise AppError("no such task")
    _record(data, "rm", args.id)
    data["tasks"].remove(t)
    storage.save(data)
    print(f"Removed #{args.id}")


def cmd_edit(args):
    if args.title is None and args.due is None and args.priority is None:
        raise AppError("nothing to edit")
    new_title = None
    if args.title is not None:
        new_title = args.title.strip()
        if not new_title:
            raise AppError("empty title")
    new_due = None
    due_changed = False
    if args.due is not None:
        if args.due == "none":
            new_due = None
            due_changed = True
        else:
            parsed = parse_date(args.due)
            if parsed is None:
                raise AppError(f"bad date: {args.due}")
            new_due = parsed
            due_changed = True
    if args.priority is not None and args.priority not in PRIORITIES:
        raise AppError("bad priority")
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        raise AppError("no such task")
    _record(data, "edit", args.id)
    if new_title is not None:
        t["title"] = new_title
    if due_changed:
        t["due"] = new_due
    if args.priority is not None:
        t["priority"] = args.priority
    storage.save(data)
    print(f"Updated #{args.id}")


def cmd_undo(args):
    data = storage.load()
    history = data.get("history", [])
    if not history:
        raise AppError("nothing to undo")
    entry = history.pop()
    data["tasks"] = copy.deepcopy(entry["tasks"])
    storage.save(data)
    print(f"Undone {entry['cmd']} #{entry['id']}")


def cmd_stats(args):
    data = storage.load()
    tasks = data["tasks"]
    today_str = today()
    print(f"total: {len(tasks)}")
    print(f"open: {sum(1 for t in tasks if not t.get('done'))}")
    print(f"done: {sum(1 for t in tasks if t.get('done'))}")
    print(f"overdue: {sum(1 for t in tasks if not t.get('done') and t.get('due') and t['due'] < today_str)}")


def _arg_parser_error(self, message):
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(1)


def main(argv):
    parser = argparse.ArgumentParser(prog="todo")
    parser.error = _arg_parser_error.__get__(parser, type(parser))
    sub = parser.add_subparsers(dest="cmd", required=True)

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

    try:
        args = parser.parse_args(argv)
        args.func(args)
    except AppError as exc:
        fail(str(exc))
    except ValueError as exc:
        fail(str(exc))
