import argparse
import copy
import sys
from datetime import datetime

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


def today_str():
    env = sys.argv and None
    import os
    val = os.environ.get("TODO_TODAY")
    if val:
        return val
    return datetime.now().strftime("%Y-%m-%d")


def push_history(data, action, task_id, snapshot):
    data.setdefault("history", [])
    data["history"].append({"action": action, "id": task_id, "snapshot": snapshot})
    data["history"] = data["history"][-10:]


def cmd_add(args):
    data = storage.load()
    title = args.title.strip()
    if not title:
        fail("Error: empty title")
    due = parse_date(args.due) if args.due else None
    if args.due and due is None:
        fail("Error: bad date")
    if args.priority not in PRIORITIES:
        fail("Error: bad priority")
    tags = []
    for t in (args.tag or []):
        t = t.strip().lower()
        if t and t not in tags:
            tags.append(t)
    task = make_task(storage.next_id(data), title, due, args.priority, tags)
    push_history(data, "add", task["id"], copy.deepcopy(task))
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
        tasks = [t for t in tasks if tag in [tg.lower() for tg in t.get("tags", [])]]
    if args.sort == "due":
        tasks = sorted(tasks, key=lambda t: (t.get("due") is None, t.get("due"), t["id"]))
    elif args.sort == "priority":
        tasks = sorted(tasks, key=lambda t: (PRIORITIES.index(t.get("priority", "normal")), t["id"]))
    else:
        tasks = sorted(tasks, key=lambda t: t["id"])
    if not tasks:
        print("No tasks")
    else:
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
    push_history(data, "done", args.id, copy.deepcopy(t))
    t["done"] = True
    storage.save(data)
    print(f"Done #{args.id}")


def cmd_rm(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("Error: no such task")
    push_history(data, "rm", args.id, copy.deepcopy(t))
    data["tasks"].remove(t)
    storage.save(data)
    print(f"Removed #{args.id}")


def cmd_edit(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("Error: no such task")
    if args.title is None and args.due is None and args.priority is None:
        fail("Error: nothing to edit")
    push_history(data, "edit", args.id, copy.deepcopy(t))
    if args.title is not None:
        title = args.title.strip()
        if not title:
            fail("Error: empty title")
        t["title"] = title
    if args.due is not None:
        if args.due == "none":
            t["due"] = None
        else:
            due = parse_date(args.due)
            if due is None:
                fail("Error: bad date")
            t["due"] = due
    if args.priority is not None:
        if args.priority not in PRIORITIES:
            fail("Error: bad priority")
        t["priority"] = args.priority
    storage.save(data)
    print(f"Updated #{args.id}")


def cmd_undo(args):
    data = storage.load()
    if not data.get("history"):
        fail("Error: nothing to undo")
    entry = data["history"].pop()
    action = entry["action"]
    tid = entry["id"]
    snapshot = entry["snapshot"]
    if action == "add":
        data["tasks"] = [t for t in data["tasks"] if t["id"] != tid]
    elif action == "rm":
        data["tasks"].append(snapshot)
        data["tasks"].sort(key=lambda t: t["id"])
    elif action in ("done", "edit"):
        for i, t in enumerate(data["tasks"]):
            if t["id"] == tid:
                data["tasks"][i] = snapshot
                break
    storage.save(data)
    print(f"Undone {action} #{tid}")


def cmd_stats(args):
    data = storage.load()
    tasks = data["tasks"]
    today = today_str()
    total = len(tasks)
    open_cnt = sum(1 for t in tasks if not t["done"])
    done_cnt = sum(1 for t in tasks if t["done"])
    overdue = 0
    for t in tasks:
        if not t["done"] and t.get("due") and t["due"] < today:
            overdue += 1
    print(f"total: {total}")
    print(f"open: {open_cnt}")
    print(f"done: {done_cnt}")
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

    args = p.parse_args(argv)
    args.func(args)
