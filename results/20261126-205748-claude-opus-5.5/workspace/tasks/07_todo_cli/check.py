import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
tmp = tempfile.mkdtemp()
F = os.path.join(tmp, "todo.json")
env = dict(os.environ, TODO_FILE=F, TODO_TODAY="2026-03-10")
bad = 0


def run(*args, code=0, out=None):
    global bad
    before = open(F, "rb").read() if os.path.exists(F) else None
    p = subprocess.run([sys.executable, os.path.join(HERE, "todo.py"), *args],
                       capture_output=True, text=True, env=env, cwd=tmp)
    if p.returncode != code:
        bad += 1
        print("CODE", args, p.returncode, p.stdout, p.stderr)
    if code == 1:
        after = open(F, "rb").read() if os.path.exists(F) else None
        if not p.stderr.startswith("Error: ") or after != before or p.stdout:
            bad += 1
            print("ERRFMT", args, repr(p.stdout), repr(p.stderr))
    if out is not None and p.stdout != out:
        bad += 1
        print("OUT", args, repr(p.stdout), "expected", repr(out))
    return p.stdout


shutil.copy(os.path.join(HERE, "data/sample_todo.json"), F)
run("list", out="#2 [ ] Позвонить бухгалтеру !high #работа\n#5 [ ] Купить молоко due:2026-03-01 !low #дом #срочно\n#6 [ ] Отчёт за квартал due:2026-04-15\n")
run("stats", out="total: 4\nopen: 3\ndone: 1\noverdue: 1\n")
run("add", "  Новая  ", "--tag", "A", "--tag", "b", "--tag", "a", "--priority", "high", out="Added #7\n")
run("list", "--tag", "B", out="#7 [ ] Новая !high #a #b\n")
run("list", "--sort", "due", "--all", out=(
    "#1 [x] Оплатить интернет due:2026-02-01\n#5 [ ] Купить молоко due:2026-03-01 !low #дом #срочно\n"
    "#6 [ ] Отчёт за квартал due:2026-04-15\n#2 [ ] Позвонить бухгалтеру !high #работа\n#7 [ ] Новая !high #a #b\n"))
run("list", "--sort", "priority", out=(
    "#2 [ ] Позвонить бухгалтеру !high #работа\n#7 [ ] Новая !high #a #b\n#6 [ ] Отчёт за квартал due:2026-04-15\n"
    "#5 [ ] Купить молоко due:2026-03-01 !low #дом #срочно\n"))
run("undo", out="Undone add #7\n")
run("add", "x", out="Added #8\n")
run("rm", "8", out="Removed #8\n")
run("add", "y", out="Added #9\n")
run("done", "9", out="Done #9\n")
run("done", "9", out="Already done #9\n")
run("undo", out="Undone done #9\n")
run("rm", "5", out="Removed #5\n")
run("undo", out="Undone rm #5\n")
run("list", out="#2 [ ] Позвонить бухгалтеру !high #работа\n#5 [ ] Купить молоко due:2026-03-01 !low #дом #срочно\n#6 [ ] Отчёт за квартал due:2026-04-15\n#9 [ ] y\n")
run("edit", "5", "--due", "none", "--title", "Молоко", "--priority", "normal", out="Updated #5\n")
run("list", "--tag", "дом", out="#5 [ ] Молоко #дом #срочно\n")
run("undo", out="Undone edit #5\n")
run("list", "--tag", "дом", out="#5 [ ] Купить молоко due:2026-03-01 !low #дом #срочно\n")
run("list", "--tag", "nope", out="No tasks\n")
# errors
run("add", "   ", code=1)
run("add", "z", "--due", "2026-02-30", code=1)
run("add", "z", "--due", "2026-2-3", code=1)
run("add", "z", "--priority", "urgent", code=1)
run("done", "100", code=1)
run("rm", "100", code=1)
run("edit", "5", code=1)
run("edit", "100", "--title", "q", code=1)
run("edit", "5", "--due", "bad", code=1)
run("list", "--sort", "bogus", code=1)
run("done", "abc", code=1)
run("bogus", code=1)
run(code=1)
# undo history limit 10, persisted
for i in range(12):
    run("add", f"t{i}")
for i in range(10):
    run("undo")
run("undo", code=1)
run("add", "after", out="Added #22\n")
os.remove(F)
run("list", out="No tasks\n")
run("undo", code=1)
run("stats", out="total: 0\nopen: 0\ndone: 0\noverdue: 0\n")
print("ok" if not bad else f"{bad} failed")
shutil.rmtree(tmp)
