import argparse
import copy
import json
import os
import sys
from datetime import datetime

from . import storage
from .models import PRIORITIES, PRIORITY_RANK, format_task, make_task, parse_date

HIST_MAX = 10


def fail(msg):
    sys.stderr.write(msg if msg.startswith("Error: ") else "Error: " + msg)
    if not msg.endswith("\n"):
        sys.stderr.write("\n")
    sys.exit(1)


def err(msg):
    fail("Error: " + msg if not msg.startswith("Error: ") else msg)


def today():
    v = os.environ.get("TODO_TODAY")
    if v:
        # validate? "today" provided presumably valid date
        return v
    return datetime.now().date().isoformat()


def find(data, task_id):
    for t in data["tasks"]:
        if t["id"] == task_id:
            return t
    return None


def today_date_str():
    return today()


def validate_date(s):
    return parse_date(s) is not None


def push_history(data, entry):
    data.setdefault("history", [])
    data["history"].append(entry)
    data["history"] = data["history"][-HIST_MAX:]


def snapshot(data):
    return {
        "tasks": copy.deepcopy(data["tasks"]),
        "next_id": data.get("next_id", 1),
    }


def cmd_add(args):
    title = args.title.strip()
    if title == "":
        fail("Error: empty title")
    due = None
    if args.due is not None:
        if not validate_date(args.due):
            fail("Error: bad date")
        due = args.due
    if args.priority not in PRIORITIES:
        fail("Error: bad priority")
    tags = []
    if args.tag:
        tags = args.tag
    # tag lowercase normalize in models; validate? tags any string okay; normalize
    data = storage.load()
    before = snapshot(data)
    tid = storage.next_id(data)
    task = make_task(tid, title, due, args.priority, tags)
    data["tasks"].append(task)
    push_history(data, {"cmd": "add", "id": tid, "before": before})
    storage.save(data)
    print(f"Added #{tid}")


def cmd_list(args):
    data = storage.load()
    tasks = [t for t in data["tasks"]]
    if not args.all:
        tasks = [t for t in tasks if not t.get("done")]
    if args.tag:
        tag_l = args.tag.strip().lower()
        tasks = [t for t in tasks if tag_l in [x.lower() for x in t.get("tags", [])]]
    if args.sort == "id":
        tasks = sorted(tasks, key=lambda t: t["id"])
    elif args.sort == "due":
        def keyf(t):
            d = t.get("due")
            return (1, "") if d is None else (0, d)
        tasks = sorted(tasks, key=keyf)
    elif args.sort == "priority":
        tasks = sorted(tasks, key=lambda t: (PRIORITY_RANK.get(t.get("priority", "normal"), 1), t["id"]))
    else:
        fail("Error: bad sort")
    # tie-break by id for due
    if args.sort == "due":
        # group by due? requirement: upon equality by id. Re-sort stable by id first
        tasks = sorted(tasks, key=lambda t: t["id"])
        tasks = sorted(tasks, key=lambda t: (1, "") if t.get("due") is None else (0, t["due"]))
    if args.sort == "priority":
        tasks = sorted(tasks, key=lambda t: t["id"])
        tasks = sorted(tasks, key=lambda t: PRIORITY_RANK.get(t.get("priority", "normal"), 1))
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
    if t.get("done"):
        print(f"Already done #{args.id}")
        return
    before = snapshot(data)
    t["done"] = True
    push_history(data, {"cmd": "done", "id": args.id, "before": before})
    storage.save(data)
    print(f"Done #{args.id}")


def cmd_rm(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("Error: no such task")
    before = snapshot(data)
    data["tasks"] = [x for x in data["tasks"] if x["id"] != args.id]
    push_history(data, {"cmd": "rm", "id": args.id, "before": before})
    storage.save(data)
    print(f"Removed #{args.id}")


def cmd_edit(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("Error: no such task")
    if args.title is None and args.due is None and args.priority is None:
        # need detect if --due none passed? argparse due="none"? We'll treat string "none"
        fail("Error: no changes")
    # We'll handle due separately: if args.due == "none"
    changed = False
    before = None
    # determine if any provided
    provided = False
    if args.title is not None:
        provided = True
    if args.due is not None:
        provided = True
    if args.priority is not None:
        provided = True
    if not provided:
        fail("Error: no changes")
    # validate
    if args.title is not None:
        nt = args.title.strip()
        if nt == "":
            fail("Error: empty title")
    if args.due is not None and args.due != "none":
        if not validate_date(args.due):
            fail("Error: bad date")
    if args.priority is not None and args.priority not in PRIORITIES:
        fail("Error: bad priority")

    before = snapshot(data)
    if args.title is not None:
        t["title"] = args.title.strip()
    if args.due is not None:
        if args.due == "none":
            t["due"] = None
        else:
            t["due"] = args.due
    if args.priority is not None:
        t["priority"] = args.priority
    push_history(data, {"cmd": "edit", "id": args.id, "before": before})
    storage.save(data)
    print(f"Updated #{args.id}")


def cmd_undo(args):
    data = storage.load()
    hist = data.get("history", [])
    if not hist:
        fail("Error: nothing to undo")
    last = hist.pop()
    # restore
    before = last["before"]
    data["tasks"] = copy.deepcopy(before["tasks"])
    data["next_id"] = before["next_id"]
    # history already popped
    storage.save(data)
    print(f"Undone {last['cmd']} #{last['id']}")


def cmd_stats(args):
    data = storage.load()
    tasks = data["tasks"]
    total = len(tasks)
    openn = sum(1 for t in tasks if not t.get("done"))
    donec = sum(1 for t in tasks if t.get("done"))
    today_s = today()
    overdue = 0
    for t in tasks:
        if not t.get("done") and t.get("due") and t["due"] < today_s:
            overdue += 1
    print(f"total: {total}")
    print(f"open: {openn}")
    print(f"done: {donec}")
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
        fail(f"Error: {ex}")
