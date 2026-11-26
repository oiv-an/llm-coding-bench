import json
import os
import shutil
import subprocess
import sys
import tempfile

from _h import check, eq, finish, task_dir

TODO = os.path.join(task_dir(), "todo.py")
SAMPLE = os.path.join(task_dir(), "data", "sample_todo.json")


class Env:
    def __init__(self, sample=False):
        self.d = tempfile.mkdtemp()
        self.f = os.path.join(self.d, "todo.json")
        if sample:
            shutil.copy(SAMPLE, self.f)

    def run(self, *args, today="2026-03-10"):
        env = dict(os.environ, TODO_FILE=self.f, TODO_TODAY=today)
        p = subprocess.run([sys.executable, TODO, *args], capture_output=True, text=True,
                           timeout=20, env=env, cwd=self.d)
        return p.returncode, p.stdout.rstrip("\n").split("\n") if p.stdout.strip() else [], p.stderr

    def out(self, *args, **kw):
        code, out, err = self.run(*args, **kw)
        if code != 0:
            raise AssertionError(f"exit {code} for {args}: {err.strip()[:200]}")
        return out

    def raw(self):
        return open(self.f, "rb").read() if os.path.exists(self.f) else None

    def err(self, *args):
        before = self.raw()
        code, out, err = self.run(*args)
        if code != 1:
            return f"exit {code} for {args}"
        if not err.startswith("Error: "):
            return f"stderr {err!r} for {args}"
        if self.raw() != before:
            return f"file changed by failed {args}"
        return True


def t_add_list():
    e = Env()
    r = [e.out("add", "  Купить молоко ", "--due", "2026-03-01", "--priority", "high", "--tag", "Дом", "--tag",
               "срочно", "--tag", "ДОМ"),
         e.out("add", "Второе")]
    return eq((r, e.out("list")), ([["Added #1"], ["Added #2"]],
                                   ["#1 [ ] Купить молоко due:2026-03-01 !high #дом #срочно", "#2 [ ] Второе"]))


def t_empty():
    return eq(Env().out("list"), ["No tasks"])


def t_ids_not_reused():
    e = Env()
    e.out("add", "a"), e.out("add", "b"), e.out("add", "c")
    e.out("rm", "3")
    e.out("rm", "2")
    return eq(e.out("add", "d"), ["Added #4"])


def t_ids_after_undo_add():
    e = Env()
    e.out("add", "a"), e.out("add", "b")
    e.out("undo")
    return eq(e.out("add", "c"), ["Added #3"])


def t_legacy():
    e = Env(sample=True)
    return eq((e.out("list", "--all"), e.out("add", "new")),
              (["#1 [x] Оплатить интернет due:2026-02-01", "#2 [ ] Позвонить бухгалтеру !high #работа",
                "#5 [ ] Купить молоко due:2026-03-01 !low #дом #срочно", "#6 [ ] Отчёт за квартал due:2026-04-15"],
               ["Added #7"]))


def t_sort():
    e = Env(sample=True)
    e.out("add", "z", "--due", "2026-01-01")
    return eq((e.out("list", "--sort", "due"), e.out("list", "--sort", "priority")),
              (["#7 [ ] z due:2026-01-01", "#5 [ ] Купить молоко due:2026-03-01 !low #дом #срочно",
                "#6 [ ] Отчёт за квартал due:2026-04-15", "#2 [ ] Позвонить бухгалтеру !high #работа"],
               ["#2 [ ] Позвонить бухгалтеру !high #работа", "#6 [ ] Отчёт за квартал due:2026-04-15",
                "#7 [ ] z due:2026-01-01", "#5 [ ] Купить молоко due:2026-03-01 !low #дом #срочно"]))


def t_tag_filter():
    e = Env(sample=True)
    return eq((e.out("list", "--tag", "ДОМ"), e.out("list", "--tag", "нет")),
              (["#5 [ ] Купить молоко due:2026-03-01 !low #дом #срочно"], ["No tasks"]))


def t_done():
    e = Env(sample=True)
    a = e.out("done", "2")
    b = e.out("done", "2")
    c = e.out("undo")
    return eq((a, b, c, e.out("list")[0]), (["Done #2"], ["Already done #2"], ["Undone done #2"],
                                            "#2 [ ] Позвонить бухгалтеру !high #работа"))


def t_rm_undo():
    e = Env(sample=True)
    before = e.out("list", "--all")
    e.out("rm", "5")
    u = e.out("undo")
    return eq((u, e.out("list", "--all")), (["Undone rm #5"], before))


def t_edit():
    e = Env(sample=True)
    a = e.out("edit", "5", "--title", "Купить кефир", "--due", "none", "--priority", "normal")
    b = e.out("edit", "6", "--due", "2026-05-01")
    return eq((a, b, e.out("list")), (["Updated #5"], ["Updated #6"], [
        "#2 [ ] Позвонить бухгалтеру !high #работа", "#5 [ ] Купить кефир #дом #срочно",
        "#6 [ ] Отчёт за квартал due:2026-05-01"]))


def t_undo_chain():
    e = Env()
    e.out("add", "a")
    for i in range(12):
        e.out("edit", "1", "--title", f"t{i}")
    outs = [e.out("undo")[0] for _ in range(10)]
    code, _, _ = e.run("undo")
    return eq((outs, code, e.out("list")), (["Undone edit #1"] * 10, 1, ["#1 [ ] t1"]))


def t_undo_mixed():
    e = Env()
    e.out("add", "a"), e.out("add", "b", "--tag", "x"), e.out("done", "1"), e.out("rm", "2")
    e.out("edit", "1", "--priority", "low")
    seq = [e.out("undo")[0] for _ in range(5)]
    return eq((seq, e.out("list", "--all")),
              (["Undone edit #1", "Undone rm #2", "Undone done #1", "Undone add #2", "Undone add #1"], ["No tasks"]))


def t_stats():
    e = Env(sample=True)
    e.out("add", "today", "--due", "2026-03-10")
    return eq(e.out("stats"), ["total: 5", "open: 4", "done: 1", "overdue: 1"])


def t_stats_today():
    e = Env(sample=True)
    return eq(e.out("stats", today="2026-04-16"), ["total: 4", "open: 3", "done: 1", "overdue: 2"])


def t_errors():
    e = Env(sample=True)
    for args in [("add", "   "), ("add", "x", "--due", "2026-02-30"), ("add", "x", "--due", "01.03.2026"),
                 ("add", "x", "--priority", "urgent"), ("done", "99"), ("rm", "99"), ("edit", "2"),
                 ("edit", "99", "--title", "x"), ("edit", "2", "--due", "2026-13-01"), ("done", "abc"),
                 ("edit", "2", "--priority", "max")]:
        r = e.err(*args)
        if r is not True:
            return r
    e2 = Env()
    return e2.err("undo")


def t_already_done_not_undoable():
    e = Env()
    e.out("add", "a")
    e.out("done", "1")
    e.out("done", "1")
    e.out("undo")
    return eq(e.out("list"), ["#1 [ ] a"])


for name, fn in list(globals().items()):
    if name.startswith("t_") and callable(fn):
        check(name, fn)
finish()
