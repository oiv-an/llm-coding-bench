import argparse
import sys
from datetime import date

from . import storage
from .models import PRIORITIES, PRIORITY_ORDER, format_task, make_task, normalize_tags, parse_date


class CliError(Exception):
    pass


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise CliError(message)


def fail(msg):
    print(msg if msg.startswith("Error: ") else "Error: " + msg, file=sys.stderr)
    sys.exit(1)


def find(data, task_id):
    for t in data["tasks"]:
        if t["id"] == task_id:
            return t
    return None


def today_str():
    value = date.today().isoformat()
    import os
    env = os.environ.get("TODO_TODAY")
    if env:
        parsed = parse_date(env.strip())
        if parsed is None:
            raise CliError("invalid TODO_TODAY")
        return parsed
    return value


def cmd_add(args):
    data = storage.load()
    title = args.title.strip()
    if not title:
        raise CliError("title must not be empty")
    due = None
    if args.due is not None:
        due = parse_date(args.due)
        if due is None:
            raise CliError("invalid due date")
    if args.priority not in PRIORITIES:
        raise CliError("bad priority")
    task_id = storage.next_id(data)
    task = make_task(task_id, title, due, args.priority, args.tag)
    before = storage.snapshot(data)
    # snapshot must reflect state before id allocation
    before["next_id"] = task_id
    data["tasks"].append(task)
    data["tasks"].sort(key=lambda t: t["id"])
    storage.push_history(data, "add", task_id, before)
    storage.save(data)
    print(f"Added #{task_id}")


def cmd_list(args):
    data = storage.load()
    tasks = list(data["tasks"])
    if not args.all:
        tasks = [t for t in tasks if not t["done"]]
    if args.tag is not None:
        wanted = args.tag.strip().lower()
        tasks = [t for t in tasks if wanted in t.get("tags", [])]
    if args.sort == "id":
        tasks = sorted(tasks, key=lambda t: t["id"])
    elif args.sort == "due":
        tasks = sorted(tasks, key=lambda t: (t.get("due") is None, t.get("due") or "", t["id"]))
    elif args.sort == "priority":
        tasks = sorted(tasks, key=lambda t: (PRIORITY_ORDER.get(t.get("priority", "normal"), 1), t["id"]))
    else:
        raise CliError("bad sort field")
    if not tasks:
        print("No tasks")
        return
    for t in tasks:
        print(format_task(t))


def cmd_done(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        raise CliError("no such task")
    if t["done"]:
        print(f"Already done #{args.id}")
        return
    before = storage.snapshot(data)
    t["done"] = True
    storage.push_history(data, "done", args.id, before)
    storage.save(data)
    print(f"Done #{args.id}")


def cmd_rm(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        raise CliError("no such task")
    before = storage.snapshot(data)
    data["tasks"].remove(t)
    storage.push_history(data, "rm", args.id, before)
    storage.save(data)
    print(f"Removed #{args.id}")


def cmd_edit(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        raise CliError("no such task")
    if args.title is None and args.due is None and args.priority is None:
        raise CliError("nothing to edit")
    new_title = None
    if args.title is not None:
        new_title = args.title.strip()
        if not new_title:
            raise CliError("title must not be empty")
    new_due = t.get("due")
    if args.due is not None:
        if args.due == "none":
            new_due = None
        else:
            parsed = parse_date(args.due)
            if parsed is None:
                raise CliError("invalid due date")
            new_due = parsed
    new_priority = t.get("priority", "normal")
    if args.priority is not None:
        if args.priority not in PRIORITIES:
            raise CliError("bad priority")
        new_priority = args.priority

    before = storage.snapshot(data)
    if new_title is not None:
        t["title"] = new_title
    t["due"] = new_due
    t["priority"] = new_priority
    storage.push_history(data, "edit", args.id, before)
    storage.save(data)
    print(f"Updated #{args.id}")


def cmd_undo(args):
    data = storage.load()
    history = data.get("history", [])
    if not history:
        raise CliError("nothing to undo")
    entry = history[-1]
    restored = entry.get("state", {}).get("tasks", [])
    data["tasks"] = sorted(restored, key=lambda t: t["id"])
    max_id = max((t["id"] for t in data["tasks"]), default=0)
    data["next_id"] = max(int(data.get("next_id", 1)), max_id + 1)
    data["history"] = history[:-1]
    storage.save(data)
    print(f"Undone {entry.get('command')} #{entry.get('id')}")


def cmd_stats(args):
    data = storage.load()
    today = today_str()
    tasks = data["tasks"]
    total = len(tasks)
    done = sum(1 for t in tasks if t["done"])
    open_count = total - done
    overdue = sum(1 for t in tasks if not t["done"] and t.get("due") and t["due"] < today)
    print(f"total: {total}")
    print(f"open: {open_count}")
    print(f"done: {done}")
    print(f"overdue: {overdue}")


def build_parser():
    p = ArgumentParser(prog="todo")
    sub = p.add_subparsers(dest="cmd", required=True, parser_class=ArgumentParser)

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

    return p


def main(argv):
    try:
        parser = build_parser()
        args = parser.parse_args(argv)
        args.func(args)
    except CliError as exc:
        fail(str(exc))
    except SystemExit:
        raise
    except Exception as exc:
        fail(str(exc))
