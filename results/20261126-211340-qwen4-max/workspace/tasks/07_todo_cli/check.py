"""End-to-end checks for the todo CLI. Run: python3 check.py"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TODO = os.path.join(HERE, "todo.py")
SAMPLE = os.path.join(HERE, "data", "sample_todo.json")

tmp = tempfile.mkdtemp()
path = os.path.join(tmp, "todo.json")
env = dict(os.environ, TODO_FILE=path, TODO_TODAY="2026-03-10")


def run(*args, code=0, out=None, err=None):
    r = subprocess.run([sys.executable, TODO, *args], capture_output=True,
                       text=True, env=env, cwd=HERE)
    assert r.returncode == code, (args, r.returncode, r.stdout, r.stderr)
    if out is not None:
        assert r.stdout == out, (args, r.stdout, out)
    if err is not None:
        assert r.stderr.startswith("Error: "), (args, r.stderr)
    return r


def state():
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# empty file
run("list", out="No tasks\n")
run("stats", out="total: 0\nopen: 0\ndone: 0\noverdue: 0\n")
run("undo", code=1, err=True)
assert not os.path.exists(path)

# add + validation
run("add", "  Купить молоко  ", "--due", "2026-03-01", "--priority", "high",
    "--tag", "Дом", "--tag", "СРОЧНО", "--tag", "дом", out="Added #1\n")
assert state()["tasks"][0]["title"] == "Купить молоко"
assert state()["tasks"][0]["tags"] == ["дом", "срочно"]
run("add", "  ", code=1, err=True)
run("add", "X", "--due", "2026-02-30", code=1, err=True)
run("add", "X", "--due", "2026-3-01", code=1, err=True)
run("add", "X", "--priority", "urgent", code=1, err=True)
assert len(state()["tasks"]) == 1  # failed adds change nothing

# id never reused: rm then add
run("add", "B", out="Added #2\n")
run("rm", "2", out="Removed #2\n")
run("add", "C", out="Added #3\n")
run("rm", "999", code=1, err=True)

# done / already done (not an undoable action)
run("done", "1", out="Done #1\n")
run("done", "1", out="Already done #1\n")
run("done", "42", code=1, err=True)
run("undo", out="Undone done #1\n")  # skips 'already done'
run("undo", out="Undone add #3\n")

# list formatting, filters, sorting
run("add", "Отчёт", "--due", "2026-04-15", out="Added #4\n")
run("add", "Позвонить", "--priority", "low", "--tag", "работа", out="Added #5\n")
run("list", out="#1 [ ] Купить молоко due:2026-03-01 !high #дом #срочно\n"
                "#4 [ ] Отчёт due:2026-04-15\n"
                "#5 [ ] Позвонить !low #работа\n")
run("list", "--tag", "ДОМ", out="#1 [ ] Купить молоко due:2026-03-01 !high #дом #срочно\n")
run("list", "--sort", "due", out="#1 [ ] Купить молоко due:2026-03-01 !high #дом #срочно\n"
                                 "#4 [ ] Отчёт due:2026-04-15\n"
                                 "#5 [ ] Позвонить !low #работа\n")
run("list", "--sort", "priority", out="#1 [ ] Купить молоко due:2026-03-01 !high #дом #срочно\n"
                                      "#4 [ ] Отчёт due:2026-04-15\n"
                                      "#5 [ ] Позвонить !low #работа\n")
run("done", "1", out="Done #1\n")
run("list", "--all", "--sort", "id",
    out="#1 [x] Купить молоко due:2026-03-01 !high #дом #срочно\n"
        "#4 [ ] Отчёт due:2026-04-15\n"
        "#5 [ ] Позвонить !low #работа\n")
run("list", "--tag", "нет-такого", out="No tasks\n")

# edit
run("edit", "4", code=1, err=True)
run("edit", "4", "--title", "Отчёт за квартал", "--due", "none", "--priority", "high",
    out="Updated #4\n")
run("edit", "4", "--due", "2026-13-01", code=1, err=True)
run("edit", "4", "--priority", "xx", code=1, err=True)
run("edit", "99", "--title", "x", code=1, err=True)
run("undo", out="Undone edit #4\n")
assert state()["tasks"][1]["title"] == "Отчёт"
assert state()["tasks"][1]["due"] == "2026-04-15"

# stats + overdue via TODO_TODAY
run("stats", out="total: 3\nopen: 2\ndone: 1\noverdue: 0\n")
run("edit", "4", "--due", "2026-03-09", out="Updated #4\n")
run("stats", out="total: 3\nopen: 2\ndone: 1\noverdue: 1\n")
run("undo", out="Undone edit #4\n")
run("rm", "1", out="Removed #1\n")
run("undo", out="Undone rm #1\n")
t1 = state()["tasks"][0]
assert t1["id"] == 1 and t1["done"] is True  # restored in place with all fields

# undo restores exact prior task state, ids keep growing
before = state()["tasks"]
run("add", "Временная", out="Added #6\n")
run("undo", out="Undone add #6\n")
assert state()["tasks"] == before
run("add", "Следующая", out="Added #7\n")

# history limit 10, survives restarts (each run is a new process already)
for i in range(12):
    run("add", f"t{i}")
assert len(state()["history"]) == 10
for _ in range(10):
    run("undo")
run("undo", code=1, err=True)

# old format file
shutil.copy(SAMPLE, path)
run("list", out="#2 [ ] Позвонить бухгалтеру !high #работа\n"
                "#5 [ ] Купить молоко due:2026-03-01 !low #дом #срочно\n"
                "#6 [ ] Отчёт за квартал due:2026-04-15\n")
run("add", "Новая", out="Added #7\n")  # max id 6 + 1
run("stats", out="total: 5\nopen: 4\ndone: 1\noverdue: 1\n")
run("undo", out="Undone add #7\n")
run("rm", "6", out="Removed #6\n")
run("add", "После удаления", out="Added #8\n")  # id 7 was issued before undo

# default TODO_FILE / default today: separate env
env2 = dict(os.environ, TODO_FILE=os.path.join(tmp, "other.json"))
env2.pop("TODO_TODAY", None)
r = subprocess.run([sys.executable, TODO, "stats"], capture_output=True, text=True,
                   env=env2, cwd=HERE)
assert r.returncode == 0 and r.stdout.startswith("total: 0")

shutil.rmtree(tmp)
print("todo CLI checks OK")
