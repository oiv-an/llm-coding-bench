import argparse
import sys
import os

from . import storage
from .models import PRIORITIES, PRIORITY_RANK, format_task, make_task, parse_date, today_date

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fail(msg):
    print("Error: " + msg.lstrip("Error: ").strip(), file=sys.stderr)
    sys.exit(1)


def find(data, task_id):
    for t in data["tasks"]:
        if t["id"] == task_id:
            return t
    return None


def cmd_add(args):
    data = storage.load()
    title = args.title.strip()
    if title == "":
        fail("empty title")
    if args.priority not in PRIORITIES:
        fail("bad priority")
    due = None
    if args.due:
        due = parse_date(args.due)
        if due is None:
            fail("bad date")
    snap = storage.snapshot(data)
    task = make_task(storage.next_id(data), title, due, args.priority, args.tag)
    data["tasks"].append(task)
    storage.push_history(data, "add", task["id"], snap)
    storage.save(data)
    print(f"Added #{task['id']}")


def cmd_list(args):
    data = storage.load()
    tasks = data["tasks"]
    if not args.all:
        tasks = [t for t in tasks if not t["done"]]
    if args.tag:
        tag_low = args.tag.lower()
        tasks = [t for t in tasks if tag_low in [tg.lower() for tg in t["tags"]]]
    if args.sort == "due":
        def key(t):
            return (t["due"] is None, t["due"] if t["due"] else "", t["id"])
        tasks = sorted(tasks, key=key)
    elif args.sort == "priority":
        tasks = sorted(tasks, key=lambda t: (PRIORITY_RANK.get(t["priority"], 1), t["id"]))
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
    snap = storage.snapshot(data)
    t["done"] = True
    storage.push_history(data, "done", args.id, snap)
    storage.save(data)
    print(f"Done #{args.id}")


def cmd_rm(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("no such task")
    snap = storage.snapshot(data)
    data["tasks"].remove(t)
    storage.push_history(data, "rm", args.id, snap)
    storage.save(data)
    print(f"Removed #{args.id}")


def cmd_edit(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("no such task")
    if args.title is None and args.due is None and args.priority is None:
        # need detect if --due provided with none? argparse None means not provided; use sentinel
        fail("no fields")
    # Actually check provided
    snap = storage.snapshot(data)
    changed = False
    if args.title is not None:
        title = args.title.strip()
        if title == "":
            fail("empty title")
        t["title"] = title
        changed = True
    if args.due is not None:
        if args.due == "none":
            t["due"] = None
        else:
            d = parse_date(args.due)
            if d is None:
                fail("bad date")
            t["due"] = d
        changed = True
    if args.priority is not None:
        if args.priority not in PRIORITIES:
            fail("bad priority")
        t["priority"] = args.priority
        changed = True
    if not changed:
        fail("no fields")
    storage.push_history(data, "edit", args.id, snap)
    storage.save(data)
    print(f"Updated #{args.id}")


def cmd_undo(args):
    data = storage.load()
    entry = storage.pop_history(data)
    if entry is None:
        fail("nothing to undo")
    snap = entry["snapshot"]
    # restore tasks and next_id
    data["tasks"] = snap["tasks"]
    data["next_id"] = snap["next_id"]
    storage.save(data)
    print(f"Undone {entry['cmd']} #{entry['id']}")


def cmd_stats(args):
    data = storage.load()
    tasks = data["tasks"]
    total = len(tasks)
    done = sum(1 for t in tasks if t["done"])
    openn = total - done
    today = today_date()
    overdue = sum(1 for t in tasks if (not t["done"]) and t.get("due") and t["due"] < today)
    print(f"total: {total}")
    print(f"open: {openn}")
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
    d2 = None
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
    try:
        args.func(args)
    except SystemExit:
        raise
    except Exception as ex:
        fail(str(ex))
