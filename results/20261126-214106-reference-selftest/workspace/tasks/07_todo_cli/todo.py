#!/usr/bin/env python3
import copy
import json
import os
import sys
from datetime import date, datetime

PRIORITIES = ["low", "normal", "high"]
PRIO_RANK = {"high": 0, "normal": 1, "low": 2}
HISTORY = 10


class UserError(Exception):
    pass


def path():
    return os.environ.get("TODO_FILE", "todo.json")


def today():
    t = os.environ.get("TODO_TODAY")
    return parse_date(t) if t else date.today().isoformat()


def parse_date(s):
    try:
        if len(s) != 10:
            raise ValueError
        return datetime.strptime(s, "%Y-%m-%d").date().isoformat()
    except (ValueError, TypeError):
        raise UserError(f"bad date: {s}")


def norm_task(t):
    tags = []
    for tag in t.get("tags") or []:
        tag = str(tag).lower()
        if tag not in tags:
            tags.append(tag)
    return {
        "id": int(t["id"]),
        "title": t["title"],
        "done": bool(t.get("done", False)),
        "due": t.get("due") or None,
        "priority": t.get("priority") or "normal",
        "tags": tags,
    }


def load():
    p = path()
    if not os.path.exists(p):
        return {"next_id": 1, "tasks": [], "history": []}
    with open(p, encoding="utf-8") as f:
        raw = json.load(f)
    tasks = [norm_task(t) for t in raw.get("tasks", [])]
    mx = max((t["id"] for t in tasks), default=0)
    return {
        "next_id": max(int(raw.get("next_id", 0)), mx + 1),
        "tasks": tasks,
        "history": raw.get("history", []),
    }


def save(data):
    p = path()
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, p)


def record(data, cmd, task_id):
    data["history"].append({"cmd": cmd, "id": task_id, "tasks": copy.deepcopy(data["tasks"])})
    data["history"] = data["history"][-HISTORY:]


def find(data, raw_id):
    try:
        tid = int(raw_id)
    except ValueError:
        raise UserError(f"bad id: {raw_id}")
    for t in data["tasks"]:
        if t["id"] == tid:
            return t
    raise UserError(f"no such task: {raw_id}")


def parse_opts(args, spec):
    """spec: name -> 'flag' | 'value' | 'multi'. Returns (positionals, opts)."""
    pos, opts = [], {}
    i = 0
    while i < len(args):
        a = args[i]
        if a.startswith("--") and len(a) > 2:
            name = a[2:]
            if name not in spec:
                raise UserError(f"unknown option {a}")
            kind = spec[name]
            if kind == "flag":
                opts[name] = True
            else:
                if i + 1 >= len(args):
                    raise UserError(f"option {a} needs a value")
                i += 1
                if kind == "multi":
                    opts.setdefault(name, []).append(args[i])
                else:
                    opts[name] = args[i]
        else:
            pos.append(a)
        i += 1
    return pos, opts


def check_priority(p):
    if p not in PRIORITIES:
        raise UserError(f"bad priority: {p}")
    return p


def cmd_add(args):
    pos, o = parse_opts(args, {"due": "value", "priority": "value", "tag": "multi"})
    if len(pos) != 1:
        raise UserError("add needs exactly one TITLE")
    title = pos[0].strip()
    if not title:
        raise UserError("empty title")
    due = parse_date(o["due"]) if "due" in o else None
    prio = check_priority(o.get("priority", "normal"))
    data = load()
    tid = data["next_id"]
    record(data, "add", tid)
    task = norm_task({"id": tid, "title": title, "due": due, "priority": prio, "tags": o.get("tag", [])})
    data["tasks"].append(task)
    data["next_id"] = tid + 1
    save(data)
    return [f"Added #{tid}"]


def fmt(t):
    s = f"#{t['id']} [{'x' if t['done'] else ' '}] {t['title']}"
    if t["due"]:
        s += f" due:{t['due']}"
    if t["priority"] != "normal":
        s += f" !{t['priority']}"
    for tag in t["tags"]:
        s += f" #{tag}"
    return s


def cmd_list(args):
    pos, o = parse_opts(args, {"all": "flag", "tag": "value", "sort": "value"})
    if pos:
        raise UserError("list takes no positional arguments")
    sort = o.get("sort", "id")
    if sort not in ("id", "due", "priority"):
        raise UserError(f"bad sort: {sort}")
    tasks = load()["tasks"]
    if not o.get("all"):
        tasks = [t for t in tasks if not t["done"]]
    if "tag" in o:
        tag = o["tag"].lower()
        tasks = [t for t in tasks if tag in t["tags"]]
    if sort == "id":
        tasks.sort(key=lambda t: t["id"])
    elif sort == "due":
        tasks.sort(key=lambda t: (t["due"] is None, t["due"] or "", t["id"]))
    else:
        tasks.sort(key=lambda t: (PRIO_RANK[t["priority"]], t["id"]))
    return [fmt(t) for t in tasks] or ["No tasks"]


def one_id(args, name):
    pos, _ = parse_opts(args, {})
    if len(pos) != 1:
        raise UserError(f"{name} needs exactly one ID")
    return pos[0]


def cmd_done(args):
    raw = one_id(args, "done")
    data = load()
    t = find(data, raw)
    if t["done"]:
        return [f"Already done #{t['id']}"]
    record(data, "done", t["id"])
    t["done"] = True
    save(data)
    return [f"Done #{t['id']}"]


def cmd_rm(args):
    raw = one_id(args, "rm")
    data = load()
    t = find(data, raw)
    record(data, "rm", t["id"])
    data["tasks"].remove(t)
    save(data)
    return [f"Removed #{t['id']}"]


def cmd_edit(args):
    pos, o = parse_opts(args, {"title": "value", "due": "value", "priority": "value"})
    if len(pos) != 1:
        raise UserError("edit needs exactly one ID")
    if not o:
        raise UserError("nothing to edit")
    data = load()
    t = find(data, pos[0])
    new = dict(t)
    if "title" in o:
        title = o["title"].strip()
        if not title:
            raise UserError("empty title")
        new["title"] = title
    if "due" in o:
        new["due"] = None if o["due"] == "none" else parse_date(o["due"])
    if "priority" in o:
        new["priority"] = check_priority(o["priority"])
    record(data, "edit", t["id"])
    t.update(new)
    save(data)
    return [f"Updated #{t['id']}"]


def cmd_undo(args):
    pos, _ = parse_opts(args, {})
    if pos:
        raise UserError("undo takes no arguments")
    data = load()
    if not data["history"]:
        raise UserError("nothing to undo")
    h = data["history"].pop()
    data["tasks"] = [norm_task(t) for t in h["tasks"]]
    save(data)
    return [f"Undone {h['cmd']} #{h['id']}"]


def cmd_stats(args):
    pos, _ = parse_opts(args, {})
    if pos:
        raise UserError("stats takes no arguments")
    tasks = load()["tasks"]
    td = today()
    op = [t for t in tasks if not t["done"]]
    return [
        f"total: {len(tasks)}",
        f"open: {len(op)}",
        f"done: {len(tasks) - len(op)}",
        f"overdue: {sum(1 for t in op if t['due'] and t['due'] < td)}",
    ]


COMMANDS = {"add": cmd_add, "list": cmd_list, "done": cmd_done, "rm": cmd_rm,
            "edit": cmd_edit, "undo": cmd_undo, "stats": cmd_stats}


def main(argv):
    try:
        if not argv or argv[0] not in COMMANDS:
            raise UserError("unknown command")
        for line in COMMANDS[argv[0]](argv[1:]):
            print(line)
        return 0
    except UserError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
