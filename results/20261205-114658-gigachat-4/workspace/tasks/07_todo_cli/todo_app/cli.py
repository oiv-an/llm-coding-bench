#!/usr/bin/env python3
import json
import os
import sys
from datetime import datetime


PRIORITIES = ["low", "normal", "high"]


def parse_date(s):
    if not s:
        return None
    try:
        datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        return None
    return s


def make_task(task_id, title, due=None, priority="normal", tags=None):
    return {
        "id": task_id,
        "title": title,
        "done": False,
        "due": due,
        "priority": priority,
        "tags": tags or [],
    }


def format_task(t):
    mark = "x" if t["done"] else " "
    line = f"#{t['id']} [{mark}] {t['title']}"
    if t.get("due"):
        line += f" due:{t['due']}"
    if t["priority"] != "normal":
        line += f" !{t['priority']}"
    for tag in t["tags"]:
        line += f" #{tag}"
    return line


def data_path():
    return os.environ.get("TODO_FILE", "todo.json")


def load():
    path = data_path()
    if not os.path.exists(path):
        return {"tasks": [], "next_id": 1, "history": []}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if "tasks" not in data:
        data["tasks"] = []
    if "next_id" not in data:
        data["next_id"] = max((t.get("id", 0) for t in data["tasks"]), default=0) + 1
    if "history" not in data:
        data["history"] = []
    for t in data["tasks"]:
        t.setdefault("priority", "normal")
        t.setdefault("tags", [])
    return data


def save(data):
    with open(data_path(), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def next_id(data):
    nid = data.get("next_id", 1)
    data["next_id"] = nid + 1
    return nid


def push_history(data, action, task_id, snapshot):
    data.setdefault("history", [])
    data["history"].append({"action": action, "id": task_id, "snapshot": snapshot})
    if len(data["history"]) > 10:
        data["history"] = data["history"][-10:]


def fail(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)


def find(data, task_id):
    for t in data["tasks"]:
        if t["id"] == task_id:
            return t
    return None


def today():
    return os.environ.get("TODO_TODAY") or datetime.now().strftime("%Y-%m-%d")


def cmd_add(args):
    data = load()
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
    tags = []
    if args.tag:
        for t in args.tag:
            t = t.strip().lower()
            if t and t not in tags:
                tags.append(t)
    task = make_task(next_id(data), title, due, args.priority, tags)
    data["tasks"].append(task)
    push_history(data, "add", task["id"], None)
    save(data)
    print(f"Added #{task['id']}")


def cmd_list(args):
    data = load()
    tasks = data["tasks"]
    if not args.all:
        tasks = [t for t in tasks if not t["done"]]
    if args.tag:
        tag = args.tag.lower()
        tasks = [t for t in tasks if tag in [x.lower() for x in t.get("tags", [])]]
    if args.sort == "due":
        tasks = sorted(tasks, key=lambda t: (t.get("due") is not None, t.get("due") or ""))
    elif args.sort == "priority":
        order = {"high": 0, "normal": 1, "low": 2}
        tasks = sorted(tasks, key=lambda t: (order.get(t.get("priority"), 1), t["id"]))
    else:
        tasks = sorted(tasks, key=lambda t: t["id"])
    if not tasks:
        print("No tasks")
    else:
        for t in tasks:
            print(format_task(t))


def cmd_done(args):
    data = load()
    t = find(data, args.id)
    if t is None:
        fail("Error: no such task")
    if t["done"]:
        print(f"Already done #{args.id}")
        return
    snapshot = json.loads(json.dumps(t))
    t["done"] = True
    push_history(data, "done", args.id, snapshot)
    save(data)
    print(f"Done #{args.id}")


def cmd_rm(args):
    data = load()
    t = find(data, args.id)
    if t is None:
        fail("Error: no such task")
    snapshot = json.loads(json.dumps(t))
    data["tasks"].remove(t)
    push_history(data, "rm", args.id, snapshot)
    save(data)
    print(f"Removed #{args.id}")


def cmd_edit(args):
    data = load()
    t = find(data, args.id)
    if t is None:
        fail("Error: no such task")
    if not any([args.title is not None, args.due is not None, args.priority is not None]):
        fail("Error: no changes")
    snapshot = json.loads(json.dumps(t))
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
    push_history(data, "edit", args.id, snapshot)
    save(data)
    print(f"Updated #{args.id}")


def cmd_undo(args):
    data = load()
    if not data.get("history"):
        fail("Error: nothing to undo")
    h = data["history"].pop()
    action = h["action"]
    tid = h["id"]
    snapshot = h.get("snapshot")
    if action == "add":
        data["tasks"] = [t for t in data["tasks"] if t["id"] != tid]
    elif action == "done":
        for t in data["tasks"]:
            if t["id"] == tid:
                t.update(snapshot)
                break
    elif action == "rm":
        data["tasks"].append(snapshot)
        data["tasks"].sort(key=lambda t: t["id"])
    elif action == "edit":
        for t in data["tasks"]:
            if t["id"] == tid:
                t.update(snapshot)
                break
    save(data)
    print(f"Undone {action} #{tid}")


def cmd_stats(args):
    data = load()
    tasks = data["tasks"]
    total = len(tasks)
    open_n = sum(1 for t in tasks if not t["done"])
    done_n = total - open_n
    tod = today()
    overdue = sum(1 for t in tasks if not t["done"] and t.get("due") and t["due"] < tod)
    print(f"total: {total}")
    print(f"open: {open_n}")
    print(f"done: {done_n}")
    print(f"overdue: {overdue}")


def main(argv):
    import argparse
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


if __name__ == "__main__":
    main(sys.argv[1:])
