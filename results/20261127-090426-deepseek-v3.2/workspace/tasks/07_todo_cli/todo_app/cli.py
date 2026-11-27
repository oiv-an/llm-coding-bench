import argparse
import sys

from . import storage
from .models import PRIORITIES, format_task, make_task, parse_date, today, normalize_tags, compare_for_sort, filter_by_tag, is_overdue


def fail(msg):
    sys.stderr.write(f"Error: {msg}\n")
    sys.exit(1)


def find(data, task_id):
    for t in data["tasks"]:
        if t["id"] == task_id:
            return t
    return None


def find_index(data, task_id):
    for i, t in enumerate(data["tasks"]):
        if t["id"] == task_id:
            return i
    return -1


def cmd_add(args):
    data = storage.load()
    try:
        task = make_task(storage.next_id(data), args.title, args.due, args.priority, args.tag)
    except ValueError as e:
        fail(str(e))
    # сохранить старую копию для истории
    storage.record_history(data, "add", task["id"], None)
    data["tasks"].append(task)
    storage.save(data)
    print(f"Added #{task['id']}")


def cmd_list(args):
    data = storage.load()
    tasks = data["tasks"]
    if not args.all:
        tasks = [t for t in tasks if not t["done"]]
    if args.tag:
        tasks = filter_by_tag(tasks, args.tag)
    # сортировка
    if args.sort == "due":
        tasks.sort(key=lambda t: compare_for_sort(t, "due"))
    elif args.sort == "priority":
        tasks.sort(key=lambda t: compare_for_sort(t, "priority"))
    else:  # id
        tasks.sort(key=lambda t: t["id"])
    if not tasks:
        print("No tasks")
    else:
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
    # сохранить старую копию
    storage.record_history(data, "done", args.id, t.copy())
    t["done"] = True
    storage.save(data)
    print(f"Done #{args.id}")


def cmd_rm(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("no such task")
    # сохранить задачу для восстановления
    storage.record_history(data, "rm", args.id, t.copy())
    data["tasks"].remove(t)
    storage.save(data)
    print(f"Removed #{args.id}")


def cmd_edit(args):
    data = storage.load()
    t = find(data, args.id)
    if t is None:
        fail("no such task")
    # проверка, что хотя бы один параметр передан
    if not (args.title or args.due or args.priority):
        fail("no fields to update")
    # сохранить старую копию
    storage.record_history(data, "edit", args.id, t.copy())
    if args.title is not None:
        title = args.title.strip()
        if not title:
            fail("empty title")
        t["title"] = title
    if args.due is not None:
        if args.due == "none":
            t["due"] = None
        else:
            due = parse_date(args.due)
            if due is None:
                fail("invalid date")
            t["due"] = due
    if args.priority is not None:
        if args.priority not in PRIORITIES:
            fail("bad priority")
        t["priority"] = args.priority
    storage.save(data)
    print(f"Updated #{args.id}")


def cmd_undo(args):
    data = storage.load()
    entry = storage.pop_last_action(data)
    if entry is None:
        fail("nothing to undo")
    action = entry["action"]
    task_id = entry["task_id"]
    old_state = entry["old_state"]
    if action == "add":
        # удалить добавленную задачу
        t = find(data, task_id)
        if t:
            data["tasks"].remove(t)
    elif action == "rm":
        # восстановить задачу
        if old_state:
            # вставить на старое место (по id)
            idx = find_index(data, task_id)
            if idx == -1:
                # просто добавить в конец
                data["tasks"].append(old_state)
            else:
                data["tasks"].insert(idx, old_state)
    elif action == "done":
        # снять done
        t = find(data, task_id)
        if t:
            t["done"] = False
    elif action == "edit":
        # восстановить старые поля
        t = find(data, task_id)
        if t and old_state:
            t.update(old_state)
    storage.save(data)
    print(f"Undone {action} #{task_id}")


def cmd_stats(args):
    data = storage.load()
    tasks = data["tasks"]
    total = len(tasks)
    open_count = sum(1 for t in tasks if not t["done"])
    done_count = total - open_count
    today_date = today()
    overdue = sum(1 for t in tasks if is_overdue(t, today_date))
    print(f"total: {total}")
    print(f"open: {open_count}")
    print(f"done: {done_count}")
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
    try:
        args.func(args)
    except Exception as e:
        fail(str(e))
