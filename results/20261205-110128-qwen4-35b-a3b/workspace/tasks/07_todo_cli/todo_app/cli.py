import argparse
import copy
import sys

from . import storage
from .models import PRIORITIES, format_task, make_task, parse_date, today_str


class CliError(Exception):
    pass


def fail(msg):
    print(f"Error: {msg}", file=sys.stderr)
    raise SystemExit(1)


def find(data, task_id):
    for t in data["tasks"]:
        if t["id"] == task_id:
            return t
    return None


def next_id_checked(data):
    # ids are never reused; storage keeps max ever issued + 1
    nid = data["next_id"]
    data["next_id"] = nid + 1
    return nid


def mutate(data, cmd_name, task_id):
    """Push undo snapshot of tasks list (and current next_id) BEFORE change."""
    entry = {
        "cmd": cmd_name,
        "id": task_id,
        "tasks": copy.deepcopy(data["tasks"]),
        "next_id": data["next_id"],
    }
    storage.push_history(data, entry)


def snapshot_tasks(data):
    """Deepcopy of the tasks list as it is right now."""
    return copy.deepcopy(data["tasks"])


def parse_due(value):
    """Parse a --due argument; raises ValueError on invalid date."""
    return parse_date(value)


def cmd_add(args):
    title = args.title.strip()
    if not title:
        fail("empty task title")
    due = None
    if args.due is not None:
        try:
            due = parse_due(args.due)
        except ValueError:
            fail(f"invalid date: {args.due}")
    if args.priority not in PRIORITIES:
        fail("bad priority")

    data = storage.load()
    before = snapshot_tasks(data)          # undo state without the new task
    before_next_id = data["next_id"]
    task = make_task(next_id_checked(data), title, due, args.priority, args.tag)
    entry = {"cmd": "add", "id": task["id"], "tasks": before,
             "next_id": before_next_id}
    storage.push_history(data, entry)
    data["tasks"].append(task)
    storage.save(data)
    print(f"Added #{task['id']}")


def cmd_list(args):
    try:
        today_str()  # validate $TODO_TODAY if set
    except ValueError:
        fail("invalid TODO_TODAY")
    data = storage.load()
    tasks = data["tasks"]
    if not args.all:
        tasks = [t for t in tasks if not t["done"]]
    if args.tag is not None:
        needle = args.tag.lower()
        tasks = [t for t in tasks if needle in t.get("tags", [])]

    if args.sort == "due":
        # by date; tasks without due go last; tie by id
        tasks = sorted(tasks, key=lambda t: (t["due"] is None, t["due"] or "", t["id"]))
    elif args.sort == "priority":
        rank = {"high": 0, "normal": 1, "low": 2}
        tasks = sorted(tasks, key=lambda t: (rank.get(t["priority"], 3), t["id"]))
    else:  # id ascending (default)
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
        print(f"Already done #{args.id}")  # no action -> not undoable
        return
    mutate(data, "done", args.id)   # snapshot BEFORE flipping the flag
    t["done"] = True
    storage.save(data)
    print(f"Done #{args.id}")


def cmd_rm(args):
    data = storage.load()
    if find(data, args.id) is None:
        fail("no such task")
    mutate(data, "rm", args.id)     # snapshot BEFORE removal
    data["tasks"] = [t for t in data["tasks"] if t["id"] != args.id]
    storage.save(data)
    print(f"Removed #{args.id}")


def cmd_edit(args):
    has_change = any([args.title is not None, args.due is not None,
                      args.priority is not None])
    if not has_change:
        fail("nothing to edit")

    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("no such task")

    # validate everything BEFORE mutating anything (error -> file untouched)
    new_title = None
    if args.title is not None:
        new_title = args.title.strip()
        if not new_title:
            fail("empty task title")
    set_due = False
    due = t["due"]
    if args.due == "none":
        set_due, due = True, None       # clear the date
    elif args.due is not None:
        try:
            due = parse_due(args.due)
        except ValueError:
            fail(f"invalid date: {args.due}")
        set_due = True
    priority = t["priority"]
    if args.priority is not None:
        if args.priority not in PRIORITIES:
            fail("bad priority")
        priority = args.priority

    mutate(data, "edit", args.id)       # snapshot BEFORE applying edits
    if new_title is not None:
        t["title"] = new_title
    if set_due:
        t["due"] = due
    t["priority"] = priority
    storage.save(data)
    print(f"Updated #{args.id}")


def cmd_undo(args):
    data = storage.load()
    if not data["history"]:
        fail("nothing to undo")
    entry = data["history"].pop()
    # exact restore of the tasks list as it was before the action, and the
    # next_id counter too (it only ever grew; snapshot value is the smaller one)
    restored = [dict(t) for t in copy.deepcopy(entry.get("tasks", []))]
    data["tasks"] = restored
    data["next_id"] = entry.get("next_id", data["next_id"])
    storage.save(data)
    print(f"Undone {entry['cmd']} #{entry['id']}")


def cmd_stats(args):
    try:
        today = today_str()
    except ValueError:
        fail("invalid TODO_TODAY")
    data = storage.load()
    tasks = data["tasks"]
    total = len(tasks)
    done = sum(1 for t in tasks if t["done"])
    open_n = total - done
    overdue = sum(1 for t in tasks
                  if not t["done"] and t.get("due") and t["due"] < today)
    print(f"total: {total}")
    print(f"open: {open_n}")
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
    except CliError as ex:
        fail(str(ex))
