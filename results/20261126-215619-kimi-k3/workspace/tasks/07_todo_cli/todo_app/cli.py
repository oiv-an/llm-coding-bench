import argparse
import copy
import os
import sys
from datetime import date

from . import storage
from .models import PRIORITIES, format_task, make_task, parse_date


def fail(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)


def find(data, task_id):
    for t in data["tasks"]:
        if t["id"] == task_id:
            return t
    return None


def push_history(data, cmd, before, task_id=None):
    data["history"].append({"cmd": cmd, "before": before, "task_id": task_id})
    data["history"] = data["history"][-10:]


def snapshot(data):
    return copy.deepcopy(data["tasks"])


def cmd_add(args):
    title = args.title.strip()
    if not title:
        fail("Error: empty title")
    due = None
    if args.due:
        due = parse_date(args.due)
        if due is None:
            fail("Error: bad date")
    if args.priority not in PRIORITIES:
        fail("Error: bad priority")
    data = storage.load()
    task_id = data.get("next_id", 1)
    push_history(data, "add", snapshot(data), task_id)
    task = make_task(storage.next_id(data), title, due, args.priority, args.tag)
    data["tasks"].append(task)
    storage.save(data)
    print(f"Added #{task['id']}")


def cmd_list(args):
    data = storage.load()
    tasks = data["tasks"]
    if not args.all:
        tasks = [t for t in tasks if not t["done"]]
    if args.tag:
        tag = args.tag.lower()
        tasks = [t for t in tasks if tag in t["tags"]]
    if args.sort == "due":
        tasks = sorted(tasks, key=lambda t: (t["due"] is None, t["due"] or "", t["id"]))
    elif args.sort == "priority":
        order = {"high": 0, "normal": 1, "low": 2}
        tasks = sorted(tasks, key=lambda t: (order[t["priority"]], t["id"]))
    else:
        tasks = sorted(tasks, key=lambda t: t["id"])
    if not tasks:
        print("No tasks")
        return
    for t in tasks:
        print(format_task(t))


def cmd_done(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("Error: no such task")
    if t["done"]:
        print(f"Already done #{args.id}")
        return
    push_history(data, "done", snapshot(data), args.id)
    t["done"] = True
    storage.save(data)
    print(f"Done #{args.id}")


def cmd_rm(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("Error: no such task")
    push_history(data, "rm", snapshot(data), args.id)
    data["tasks"].remove(t)
    storage.save(data)
    print(f"Removed #{args.id}")


def cmd_edit(args):
    if args.title is None and args.due is None and args.priority is None:
        fail("Error: nothing to edit")
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("Error: no such task")
    if args.title is not None:
        title = args.title.strip()
        if not title:
            fail("Error: empty title")
    if args.due is not None and args.due != "none":
        if parse_date(args.due) is None:
            fail("Error: bad date")
    if args.priority is not None and args.priority not in PRIORITIES:
        fail("Error: bad priority")
    push_history(data, "edit", snapshot(data), args.id)
    if args.title is not None:
        t["title"] = args.title.strip()
    if args.due is not None:
        t["due"] = None if args.due == "none" else args.due
    if args.priority is not None:
        t["priority"] = args.priority
    storage.save(data)
    print(f"Updated #{args.id}")


def cmd_undo(args):
    data = storage.load()
    if not data["history"]:
        fail("Error: nothing to undo")
    entry = data["history"].pop()
    data["tasks"] = entry["before"]
    storage.save(data)
    print(f"Undone {entry['cmd']} #{entry.get('task_id', '')}".rstrip())


def cmd_stats(args):
    data = storage.load()
    tasks = data["tasks"]
    total = len(tasks)
    done = sum(1 for t in tasks if t["done"])
    open_ = total - done
    today = os.environ.get("TODO_TODAY") or date.today().isoformat()
    overdue = sum(1 for t in tasks if not t["done"] and t.get("due") and t["due"] < today)
    print(f"total: {total}")
    print(f"open: {open_}")
    print(f"done: {done}")
    print(f"overdue: {overdue}")


def main(argv):
    p = argparse.ArgumentParser(prog="todo")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("add")
    a.add_argument("title")
    a.add_argument("--due")
    a.add_argument("--priority", default="normal")
    a.add_argument("--tag", action="append")
    a.set_defaults(func=cmd_add)

    l = sub.add_parser("list")
    l.add_argument("--all", action="store_true")
    l.add_argument("--tag")
    l.add_argument("--sort", default="id", choices=["id", "due", "priority"])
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
