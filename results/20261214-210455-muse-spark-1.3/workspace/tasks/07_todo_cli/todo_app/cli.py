import argparse
import copy
import datetime
import os
import sys

from . import storage
from .models import PRIORITIES, format_task, make_task, parse_date


def fail(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)


def today_str():
    return os.environ.get("TODO_TODAY") or datetime.date.today().isoformat()


def find(data, task_id):
    for t in data["tasks"]:
        if t["id"] == task_id:
            return t
    return None


def push_undo(data, action, task_id, before, after):
    """Record a reversible action. Keeps at most 10 entries."""
    data["undo"].append({"action": action, "id": task_id, "before": before, "after": after})
    if len(data["undo"]) > 10:
        data["undo"] = data["undo"][-10:]


def normalize_tags(tags):
    """Lowercase, dedupe preserving first-seen order."""
    seen = []
    for t in tags or []:
        t = t.lower()
        if t not in seen:
            seen.append(t)
    return seen


def cmd_add(args):
    data = storage.load()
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
    task_id = storage.next_id(data)
    task = make_task(task_id, title, due, args.priority, normalize_tags(args.tag))
    data["tasks"].append(task)
    data["max_id"] = max(data["max_id"], task_id)
    before = {"tasks": [t for t in data["tasks"] if t["id"] != task_id]}
    push_undo(data, "add", task_id, before, copy.deepcopy(data["tasks"]))
    storage.save(data)
    print(f"Added #{task_id}")


def cmd_list(args):
    data = storage.load()
    tasks = data["tasks"]
    if not args.all:
        tasks = [t for t in tasks if not t["done"]]
    if args.tag:
        tag_l = args.tag.lower()
        tasks = [t for t in tasks if tag_l in [x.lower() for x in t["tags"]]]
    if args.sort == "due":
        tasks = sorted(
            tasks,
            key=lambda t: (t["due"] is None, t["due"] or "", t["id"]),
        )
    elif args.sort == "priority":
        order = {"high": 0, "normal": 1, "low": 2}
        tasks = sorted(tasks, key=lambda t: (order.get(t["priority"], 1), t["id"]))
    else:  # id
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
    before = copy.deepcopy(data["tasks"])
    t["done"] = True
    push_undo(data, "done", args.id, before, copy.deepcopy(data["tasks"]))
    storage.save(data)
    print(f"Done #{args.id}")


def cmd_rm(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("Error: no such task")
    before = copy.deepcopy(data["tasks"])
    data["tasks"].remove(t)
    push_undo(data, "rm", args.id, before, copy.deepcopy(data["tasks"]))
    storage.save(data)
    print(f"Removed #{args.id}")


def cmd_edit(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("Error: no such task")
    if not (args.title is not None or args.due is not None or args.priority is not None):
        fail("Error: no fields to edit")
    before = copy.deepcopy(data["tasks"])
    if args.title is not None:
        title = args.title.strip()
        if not title:
            fail("Error: empty title")
        t["title"] = title
    if args.due is not None:
        if args.due == "none":
            t["due"] = None
        else:
            d = parse_date(args.due)
            if d is None:
                fail("Error: bad date")
            t["due"] = d
    if args.priority is not None:
        if args.priority not in PRIORITIES:
            fail("Error: bad priority")
        t["priority"] = args.priority
    push_undo(data, "edit", args.id, before, copy.deepcopy(data["tasks"]))
    storage.save(data)
    print(f"Updated #{args.id}")


def cmd_undo(args):
    data = storage.load()
    if not data["undo"]:
        fail("Error: nothing to undo")
    entry = data["undo"].pop()
    data["tasks"] = copy.deepcopy(entry["before"])
    # max_id unchanged (ids never reused)
    storage.save(data)
    print(f"Undone {entry['action']} #{entry['id']}")


def cmd_stats(args):
    data = storage.load()
    total = len(data["tasks"])
    done = sum(1 for t in data["tasks"] if t["done"])
    open_ = total - done
    today = today_str()
    overdue = sum(1 for t in data["tasks"] if not t["done"] and t.get("due") and t["due"] < today)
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
