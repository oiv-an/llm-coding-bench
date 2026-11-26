import json
import os
import shutil
import subprocess
import sys
import tempfile

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TODO_PY = os.path.join(BASE_DIR, "todo.py")
SAMPLE_JSON = os.path.join(BASE_DIR, "data", "sample_todo.json")


def run_cli(args, todo_file, today=None):
    env = os.environ.copy()
    env["TODO_FILE"] = todo_file
    if today is not None:
        env["TODO_TODAY"] = today
    else:
        env.pop("TODO_TODAY", None)
    return subprocess.run(
        [sys.executable, TODO_PY, *args],
        cwd=BASE_DIR,
        env=env,
        capture_output=True,
        text=True,
    )


def test_old_format_and_list_sort_stats():
    with tempfile.TemporaryDirectory() as tmp:
        tf = os.path.join(tmp, "todo.json")
        shutil.copy(SAMPLE_JSON, tf)
        before_bytes = open(tf, "rb").read()

        # Default list (open only, sorted by id)
        r = run_cli(["list"], tf)
        assert r.returncode == 0, r.stderr
        assert r.stdout.splitlines() == [
            "#2 [ ] Позвонить бухгалтеру !high #работа",
            "#5 [ ] Купить молоко due:2026-03-01 !low #дом #срочно",
            "#6 [ ] Отчёт за квартал due:2026-04-15",
        ]

        # list --all
        r = run_cli(["list", "--all"], tf)
        assert r.returncode == 0
        assert r.stdout.splitlines()[0] == "#1 [x] Оплатить интернет due:2026-02-01"
        assert len(r.stdout.splitlines()) == 4

        # list --sort due (None at end!)
        r = run_cli(["list", "--sort", "due"], tf)
        assert r.returncode == 0, r.stderr
        assert [line.split()[0] for line in r.stdout.splitlines()] == ["#5", "#6", "#2"]

        # list --sort priority (high, normal, low)
        r = run_cli(["list", "--sort", "priority"], tf)
        assert r.returncode == 0
        assert [line.split()[0] for line in r.stdout.splitlines()] == ["#2", "#6", "#5"]

        # list --tag case-insensitive
        r = run_cli(["list", "--tag", "СРОЧНО"], tf)
        assert r.returncode == 0
        assert r.stdout.strip() == "#5 [ ] Купить молоко due:2026-03-01 !low #дом #срочно"

        # list empty result
        r = run_cli(["list", "--tag", "nonexistent"], tf)
        assert r.returncode == 0
        assert r.stdout.strip() == "No tasks"

        # stats with TODO_TODAY
        r = run_cli(["stats"], tf, today="2026-03-01")
        assert r.returncode == 0
        assert r.stdout.splitlines() == ["total: 4", "open: 3", "done: 1", "overdue: 0"]

        r = run_cli(["stats"], tf, today="2026-03-02")
        assert r.returncode == 0
        assert r.stdout.splitlines() == ["total: 4", "open: 3", "done: 1", "overdue: 1"]

        # File unchanged by read-only commands
        assert open(tf, "rb").read() == before_bytes

        # Adding to old-format file gets max_id + 1 = 7!
        r = run_cli(["add", "  Новая задача  ", "--tag", "Дом", "--tag", "дом", "--tag", "Важно"], tf)
        assert r.returncode == 0
        assert r.stdout.strip() == "Added #7"

        r = run_cli(["list", "--tag", "дом"], tf)
        assert "#7 [ ] Новая задача #дом #важно" in r.stdout


def test_edit_done_rm_undo_and_id_monotonicity():
    with tempfile.TemporaryDirectory() as tmp:
        tf = os.path.join(tmp, "todo.json")

        # Missing file -> No tasks & zero stats
        r = run_cli(["list"], tf)
        assert r.returncode == 0 and r.stdout.strip() == "No tasks"
        assert not os.path.exists(tf)

        r = run_cli(["stats"], tf, today="2026-03-01")
        assert r.returncode == 0
        assert r.stdout.splitlines() == ["total: 0", "open: 0", "done: 0", "overdue: 0"]
        assert not os.path.exists(tf)

        # Add #1, #2, #3
        assert run_cli(["add", "Task 1", "--due", "2026-03-10"], tf).stdout.strip() == "Added #1"
        assert run_cli(["add", "Task 2", "--priority", "high", "--tag", "A"], tf).stdout.strip() == "Added #2"
        assert run_cli(["add", "Task 3"], tf).stdout.strip() == "Added #3"

        # Edit #1
        r = run_cli(["edit", "1", "--title", "  Task 1 edited ", "--due", "none", "--priority", "low"], tf)
        assert r.returncode == 0 and r.stdout.strip() == "Updated #1"
        r = run_cli(["list"], tf)
        assert r.stdout.splitlines()[0] == "#1 [ ] Task 1 edited !low"

        # Done #2, then Done #2 again (Already done -> not in undo history!)
        r = run_cli(["done", "2"], tf)
        assert r.returncode == 0 and r.stdout.strip() == "Done #2"
        r = run_cli(["done", "2"], tf)
        assert r.returncode == 0 and r.stdout.strip() == "Already done #2"

        # Rm #2
        r = run_cli(["rm", "2"], tf)
        assert r.returncode == 0 and r.stdout.strip() == "Removed #2"

        # Undo rm #2 -> restores #2 between #1 and #3 with done=True, !high, #a
        r = run_cli(["undo"], tf)
        assert r.returncode == 0 and r.stdout.strip() == "Undone rm #2"
        r = run_cli(["list", "--all"], tf)
        assert r.stdout.splitlines() == [
            "#1 [ ] Task 1 edited !low",
            "#2 [x] Task 2 !high #a",
            "#3 [ ] Task 3",
        ]

        # Undo done #2 (not the no-op Already done!)
        r = run_cli(["undo"], tf)
        assert r.returncode == 0 and r.stdout.strip() == "Undone done #2"
        r = run_cli(["list"], tf)
        assert "#2 [ ] Task 2 !high #a" in r.stdout

        # Undo edit #1
        r = run_cli(["undo"], tf)
        assert r.returncode == 0 and r.stdout.strip() == "Undone edit #1"
        r = run_cli(["list"], tf)
        assert r.stdout.splitlines()[0] == "#1 [ ] Task 1 due:2026-03-10"

        # Undo add #3 -> #3 removed, next add MUST be #4!
        r = run_cli(["undo"], tf)
        assert r.returncode == 0 and r.stdout.strip() == "Undone add #3"
        r = run_cli(["add", "Task 4"], tf)
        assert r.returncode == 0 and r.stdout.strip() == "Added #4"


def test_undo_limit_10():
    with tempfile.TemporaryDirectory() as tmp:
        tf = os.path.join(tmp, "todo.json")
        for i in range(1, 13):
            r = run_cli(["add", f"T{i}"], tf)
            assert r.returncode == 0 and r.stdout.strip() == f"Added #{i}"
        # 10 undos succeed (#12 down to #3)
        for i in range(12, 2, -1):
            r = run_cli(["undo"], tf)
            assert r.returncode == 0 and r.stdout.strip() == f"Undone add #{i}"
        # 11th undo fails
        r = run_cli(["undo"], tf)
        assert r.returncode == 1
        assert r.stderr.startswith("Error: ")
        # Remaining tasks are #1 and #2, next add is #13
        r = run_cli(["list"], tf)
        assert r.stdout.splitlines() == ["#1 [ ] T1", "#2 [ ] T2"]
        r = run_cli(["add", "T13"], tf)
        assert r.stdout.strip() == "Added #13"


def test_errors_preserve_file():
    with tempfile.TemporaryDirectory() as tmp:
        tf = os.path.join(tmp, "todo.json")
        run_cli(["add", "Keep me"], tf)
        snapshot = open(tf, "rb").read()

        bad_cmds = [
            ["add", "   "],
            ["add", "X", "--due", "2026-02-30"],
            ["add", "X", "--due", "2026-3-1"],
            ["add", "X", "--due", "not-a-date"],
            ["add", "X", "--due", ""],
            ["add", "X", "--priority", "urgent"],
            ["list", "--sort", "unknown"],
            ["done", "999"],
            ["rm", "999"],
            ["edit", "1"],
            ["edit", "999", "--title", "Hi"],
            ["edit", "1", "--title", "   "],
            ["edit", "1", "--due", "2026-02-29"],
            ["edit", "1", "--priority", "super"],
            ["unknowncmd"],
        ]
        for cmd in bad_cmds:
            r = run_cli(cmd, tf)
            assert r.returncode == 1, f"Expected exit 1 for {cmd}, got {r.returncode}"
            assert r.stderr.startswith("Error: "), f"Expected 'Error: ' in stderr for {cmd}, got {r.stderr!r}"
            assert r.stdout == "", f"Expected empty stdout on error for {cmd}, got {r.stdout!r}"
            assert open(tf, "rb").read() == snapshot, f"File modified on error for {cmd}"


if __name__ == "__main__":
    test_old_format_and_list_sort_stats()
    test_edit_done_rm_undo_and_id_monotonicity()
    test_undo_limit_10()
    test_errors_preserve_file()
    print("Task 07: ALL TESTS PASSED")
