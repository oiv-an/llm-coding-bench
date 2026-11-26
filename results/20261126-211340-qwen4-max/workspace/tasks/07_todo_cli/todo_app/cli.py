import argparse
import copy
import os
import sys
from datetime import date

from . import storage
from .models import PRIORITIES, PRIORITY_ORDER, format_task, make_task, parse_date


def fail(msg):
    print(f"Error: {msg}", file=sys.stderr)
    sys.exit(1)


def find(data, task_id):
    for t in data["tasks"]:
        if t["id"] == task_id:
            return t
    return None


def today():
    env = os.environ.get("TODO_TODAY")
    if env:
        try:
            return parse_date(env)
        except ValueError:
            fail("bad TODO_TODAY date")
    return date.today().isoformat()


def commit(data, command, task_id, before):
    storage.push_history(data, command, task_id, before)
    storage.save(data)


def cmd_add(args):
    data = storage.load()
    title = args.title.strip()
    if not title:
        fail("empty title")
    due = None
    if args.due:
        try:
            due = parse_date(args.due)
        except ValueError:
            fail("bad due date")
    if args.priority not in PRIORITIES:
        fail("bad priority")
    before = copy.deepcopy(data["tasks"])
    task = make_task(storage.next_id(data), title, due, args.priority, args.tag)
    data["tasks"].append(task)
    data["next_id"] = task["id"] + 1
    commit(data, "add", task["id"], before)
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
        tasks = sorted(tasks, key=lambda t: (PRIORITY_ORDER[t["priority"]], t["id"]))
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
        fail("no such task")
    if t["done"]:
        print(f"Already done #{args.id}")
        return
    before = copy.deepcopy(data["tasks"])
    t["done"] = True
    commit(data, "done", args.id, before)
    print(f"Done #{args.id}")


def cmd_rm(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("no such task")
    before = copy.deepcopy(data["tasks"])
    data["tasks"].remove(t)
    commit(data, "rm", args.id, before)
    print(f"Removed #{args.id}")


def cmd_edit(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("no such task")
    if args.title is None and args.due is None and args.priority is None:
        fail("nothing to edit")
    new = dict(t)
    if args.title is not None:
        title = args.title.strip()
        if not title:
            fail("empty title")
        new["title"] = title
    if args.due is not None:
        if args.due == "none":
            new["due"] = None
        else:
            try:
                new["due"] = parse_date(args.due)
            except ValueError:
                fail("bad due date")
    if args.priority is not None:
        if args.priority not in PRIORITIES:
            fail("bad priority")
        new["priority"] = args.priority
    before = copy.deepcopy(data["tasks"])
    t.update(new)
    commit(data, "edit", args.id, before)
    print(f"Updated #{args.id}")


def cmd_undo(args):
    data = storage.load()
    if not data["history"]:
        fail("nothing to undo")
    entry = data["history"].pop()
    data["tasks"] = entry["tasks"]
    # next_id is intentionally NOT rolled back: ids are never reused.
    storage.save(data)
    print(f"Undone {entry['cmd']} #{entry['id']}")


def cmd_stats(args):
    data = storage.load()
    tasks = data["tasks"]
    today_s = today()
    total = len(tasks)
    done = sum(1 for t in tasks if t["done"])
    open_ = total - done
    overdue = sum(
        1 for t in tasks
        if not t["done"] and t["due"] and t["due"] < today_s
    )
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
