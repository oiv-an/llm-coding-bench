import argparse
import sys

from . import storage
from .models import PRIORITIES, format_task, make_task, parse_date


def fail(msg):
    print(msg)
    sys.exit(1)


def find(data, task_id):
    for t in data["tasks"]:
        if t["id"] == task_id:
            return t
    return None


def cmd_add(args):
    data = storage.load()
    due = None
    if args.due:
        due = parse_date(args.due)
    if args.priority not in PRIORITIES:
        fail("Error: bad priority")
    task = make_task(storage.next_id(data), args.title, due, args.priority, args.tag)
    data["tasks"].append(task)
    storage.save(data)
    print(f"Added #{task['id']}")


def cmd_list(args):
    data = storage.load()
    tasks = data["tasks"]
    if not args.all:
        tasks = [t for t in tasks if not t["done"]]
    if args.tag:
        tasks = [t for t in tasks if args.tag in t["tags"]]
    if args.sort == "due":
        tasks = sorted(tasks, key=lambda t: t["due"])
    elif args.sort == "priority":
        tasks = sorted(tasks, key=lambda t: t["priority"])
    for t in tasks:
        print(format_task(t))


def cmd_done(args):
    data = storage.load()
    t = find(data, args.id)
    t["done"] = True
    storage.save(data)
    print(f"Done #{args.id}")


def cmd_rm(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("Error: no such task")
    data["tasks"].remove(t)
    storage.save(data)
    print(f"Removed #{args.id}")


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
    l.add_argument("--sort", default="id")
    l.set_defaults(func=cmd_list)

    d = sub.add_parser("done")
    d.add_argument("id", type=int)
    d.set_defaults(func=cmd_done)

    r = sub.add_parser("rm")
    r.add_argument("id", type=int)
    r.set_defaults(func=cmd_rm)

    args = p.parse_args(argv)
    args.func(args)
