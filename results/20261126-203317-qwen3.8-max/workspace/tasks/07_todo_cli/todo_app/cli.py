import argparse
import copy
import os
import sys
from datetime import date, datetime

from . import storage
from .models import PRIORITIES, PRIORITY_RANK, format_task, make_task, parse_date


def fail(msg):
    # ensure Error: prefix
    if not msg.startswith("Error: "):
        msg = "Error: " + msg
    print(msg, file=sys.stderr)
    sys.exit(1)


def today_str():
    v = os.environ.get("TODO_TODAY")
    if v:
        d = parse_date(v)
        if d is None:
            # treat as invalid? but spec says date; assume valid
            return v
        return d
    return date.today().isoformat()


def find(data, task_id):
    for t in data["tasks"]:
        if t["id"] == task_id:
            return t
    return None


def validate_title(title):
    t = title.strip()
    if t == "":
        fail("title cannot be empty")
    return t


def cmd_add(args):
    title = validate_title(args.title)
    due = None
    if args.due is not None:
        due = parse_date(args.due)
        if due is None:
            fail("invalid date")
    priority = args.priority
    if priority not in PRIORITIES:
        fail("bad priority")
    data = storage.load()
    snapshot = copy.deepcopy(data["tasks"])
    tid = storage.next_id(data)
    task = make_task(tid, title, due, priority, args.tag or [])
    data["tasks"].append(task)
    storage.push_undo(data, "add", tid, snapshot)
    storage.save(data)
    print(f"Added #{task['id']}")


def cmd_list(args):
    data = storage.load()
    tasks = data["tasks"]
    if not args.all:
        tasks = [t for t in tasks if not t.get("done")]
    if args.tag:
        tag = args.tag.strip().lower()
        tasks = [t for t in tasks if tag in [x.lower() for x in t.get("tags", [])]]
    if args.sort == "id":
        tasks = sorted(tasks, key=lambda t: t["id"])
    elif args.sort == "due":
        tasks = sorted(tasks, key=lambda t: (t.get("due") is None, t.get("due") or "", t["id"]))
    elif args.sort == "priority":
        tasks = sorted(tasks, key=lambda t: (PRIORITY_RANK.get(t.get("priority", "normal"), 1), t["id"]))
    else:
        fail("bad sort")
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
    if t.get("done"):
        print(f"Already done #{args.id}")
        return
    snapshot = copy.deepcopy(data["tasks"])
    t["done"] = True
    storage.push_undo(data, "done", args.id, snapshot)
    storage.save(data)
    print(f"Done #{args.id}")


def cmd_rm(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("no such task")
    snapshot = copy.deepcopy(data["tasks"])
    data["tasks"] = [x for x in data["tasks"] if x["id"] != args.id]
    storage.push_undo(data, "rm", args.id, snapshot)
    storage.save(data)
    print(f"Removed #{args.id}")


def cmd_edit(args):
    if args.title is None and args.due is None and args.priority is None:
        fail("no changes")
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("no such task")
    snapshot = copy.deepcopy(data["tasks"])
    if args.title is not None:
        t["title"] = validate_title(args.title)
    if args.due is not None:
        if args.due.lower() == "none":
            t["due"] = None
        else:
            d = parse_date(args.due)
            if d is None:
                fail("invalid date")
            t["due"] = d
    if args.priority is not None:
        if args.priority not in PRIORITIES:
            fail("bad priority")
        t["priority"] = args.priority
    storage.push_undo(data, "edit", args.id, snapshot)
    storage.save(data)
    print(f"Updated #{args.id}")


def cmd_undo(args):
    data = storage.load()
    entry = storage.pop_undo(data)
    if entry is None:
        fail("nothing to undo")
    # restore snapshot
    data["tasks"] = copy.deepcopy(entry["snapshot"])
    # note: next_id stays? "id never reused" means don't decrement. keep next_id.
    storage.save(data)
    cmd = entry["cmd"]
    # command name mapping? stored as add/done/rm/edit
    name_map = {"add": "add", "done": "done", "rm": "rm", "edit": "edit"}
    print(f"Undone {name_map.get(cmd, cmd)} #{entry['id']}")


def cmd_stats(args):
    data = storage.load()
    tasks = data["tasks"]
    total = len(tasks)
    openn = sum(1 for t in tasks if not t.get("done"))
    done = sum(1 for t in tasks if t.get("done"))
    today = today_str()
    overdue = sum(1 for t in tasks if (not t.get("done")) and t.get("due") and t["due"] < today)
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
