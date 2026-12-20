import argparse
import json
import os
import sys
from datetime import datetime

from . import storage
from .models import ORDER, PRIORITIES, format_task, make_task, normalize_tags, parse_date


def today():
    s = os.environ.get("TODO_TODAY")
    if s:
        d = parse_date(s)
        if d is None:
            print("Error: invalid TODO_TODAY date %s" % s, file=sys.stderr)
            sys.exit(1)
        return d
    return datetime.now().strftime("%Y-%m-%d")


def fail(msg):
    print("Error: %s" % msg, file=sys.stderr)
    sys.exit(1)


def cmd_add(args):
    data = storage.load()
    title = args.title.strip()
    if not title:
        fail("empty title")
    if args.priority not in PRIORITIES:
        fail("bad priority")
    due = None
    if args.due is not None:
        due = parse_date(args.due)
        if due is None:
            fail("invalid date %s" % args.due)
    task = make_task(storage.next_id(data), title, due, args.priority, normalize_tags(args.tag or []))
    data["tasks"].append(task)
    storage.save(data)
    _record("add", task["id"], data)
    print("Added #%d" % task["id"])


def _record(cmd, tid, data):
    hist = storage.load_history()
    hist.append({"cmd": cmd, "id": tid, "data": data})
    if len(hist) > 10:
        hist = hist[-10:]
    storage.save_history(hist)


def cmd_list(args):
    data = storage.load()
    tasks = data["tasks"]
    if not args.all:
        tasks = [t for t in tasks if not t.get("done")]
    if args.tag:
        tag = args.tag.lower()
        tasks = [t for t in tasks if tag in [x.lower() for x in t.get("tags", [])]]
    if args.sort == "due":
        tasks = sorted(tasks, key=lambda t: (t.get("due") is None, t.get("due") or ""))
    elif args.sort == "priority":
        tasks = sorted(tasks, key=lambda t: (ORDER.get(t.get("priority"), 9), t["id"]))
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
        fail("no such task %d" % args.id)
    if t["done"]:
        print("Already done #%d" % args.id)
        return
    data["tasks"] = [x for x in data["tasks"] if x is not t]
    storage.save(data)
    _record("done", args.id, data)
    print("Done #%d" % args.id)


def cmd_rm(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("no such task %d" % args.id)
    data["tasks"] = [x for x in data["tasks"] if x is not t]
    storage.save(data)
    _record("rm", args.id, data)
    print("Removed #%d" % args.id)


def cmd_edit(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("no such task %d" % args.id)
    if args.title is not None:
        title = args.title.strip()
        if not title:
            fail("empty title")
        t["title"] = title
    if args.due is not None:
        due = parse_date(args.due)
        if due is None:
            fail("invalid date %s" % args.due)
        t["due"] = due
    elif args.due_none:
        t["due"] = None
    if args.priority is not None:
        if args.priority not in PRIORITIES:
            fail("bad priority")
        t["priority"] = args.priority
    storage.save(data)
    _record("edit", args.id, data)
    print("Updated #%d" % args.id)


def cmd_undo(args):
    hist = storage.load_history()
    if not hist:
        fail("nothing to undo")
    entry = hist.pop()
    storage.save_history(hist)
    data = storage.load()
    if entry.get("data"):
        data["tasks"] = entry["data"]["tasks"]
    storage.save(data)
    print("Undone %s #%s" % (entry.get("cmd"), entry.get("id")))


def cmd_stats(args):
    data = storage.load()
    tasks = data["tasks"]
    total = len(tasks)
    open_c = sum(1 for t in tasks if not t.get("done"))
    done_c = total - open_c
    ts = today()
    overdue = sum(1 for t in tasks if not t.get("done") and t.get("due") and t["due"] < ts)
    print("total: %d" % total)
    print("open: %d" % open_c)
    print("done: %d" % done_c)
    print("overdue: %d" % overdue)


def find(data, tid):
    for t in data["tasks"]:
        if t.get("id") == tid:
            return t
    return None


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

    e = sub.add_parser("edit")
    e.add_argument("id", type=int)
    e.add_argument("--title")
    e.add_argument("--due")
    e.add_argument("--none", dest="due_none", action="store_true")
    e.add_argument("--priority", default=None)
    e.set_defaults(func=cmd_edit)

    u = sub.add_parser("undo")
    u.set_defaults(func=cmd_undo)

    s = sub.add_parser("stats")
    s.set_defaults(func=cmd_stats)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main(sys.argv[1:])
