#!/usr/bin/env python3
"""Run hidden tests against a solved copy of the SBER workspace.

Usage:
  python3 grade.py <workspace_root> [--out results_dir] [--only 01,05]

<workspace_root> must contain tasks/<NN>_*/ folders (the live SBER folder or an archived copy).
Writes grade.json and GRADE.md into --out (default: <workspace_root>/..).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.join(HERE, "tests")

TASKS = [
    ("01", "01_contacts", "t01_contacts.py", 60),
    ("02", "02_slugify", "t02_slugify.py", 60),
    ("03", "03_orders_report", "t03_orders_report.py", 60),
    ("04", "04_money_words", "t04_money_words.py", 60),
    ("05", "05_invoice_php", "t05_invoice_php.php", 60),
    ("06", "06_log_stats", "t06_log_stats.py", 180),
    ("07", "07_todo_cli", "t07_todo_cli.py", 180),
    ("08", "08_roster", "t08_roster.py", 280),
    ("09", "09_calc", "t09_calc.py", 120),
    ("10", "10_kvstore", "t10_kvstore.py", 280),
]


def run_one(task_src, test, limit):
    # work on a throwaway copy so tests never touch the archived solution
    work = tempfile.mkdtemp(prefix="sber_grade_")
    task_dir = os.path.join(work, os.path.basename(task_src))
    shutil.copytree(task_src, task_dir, ignore=shutil.ignore_patterns("__pycache__", "todo.json"))
    if test.endswith(".php"):
        cmd = ["php", os.path.join(TESTS, test), task_dir]
    else:
        cmd = [sys.executable, os.path.join(TESTS, test), task_dir]
    env = dict(os.environ, PYTHONPATH=TESTS, PYTHONDONTWRITEBYTECODE="1")
    t = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=limit, env=env, cwd=work)
        out, err = p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        err = f"TIMEOUT after {limit}s"
    dt = time.time() - t
    shutil.rmtree(work, ignore_errors=True)
    marker = "@@RESULT@@"
    if marker in out:
        res = json.loads(out.rsplit(marker, 1)[1].strip().splitlines()[0])
    else:
        res = {"passed": 0, "total": 1, "fails": [f"test runner crashed: {err.strip()[-500:]}"]}
    res["seconds"] = round(dt, 1)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--out")
    ap.add_argument("--only")
    ap.add_argument("--merge", action="store_true",
                    help="keep other tasks from existing <out>/grade.json, re-grade only --only tasks")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    out = os.path.abspath(a.out or os.path.join(root, ".."))
    only = set(a.only.split(",")) if a.only else None
    os.makedirs(out, exist_ok=True)

    results = {}
    prev = os.path.join(out, "grade.json")
    if a.merge and os.path.exists(prev):
        old = json.load(open(prev, encoding="utf-8"))["tasks"]
        results = {num: old[num] for num, *_ in TASKS if num in old and not (only and num in only)}
    for num, folder, test, limit in TASKS:
        if only and num not in only:
            continue
        src = os.path.join(root, "tasks", folder)
        if not os.path.isdir(src):
            results[num] = {"passed": 0, "total": 1, "fails": ["task folder missing"], "seconds": 0}
        else:
            results[num] = run_one(src, test, limit)
        r = results[num]
        print(f"{num} {folder:18s} {r['passed']:3d}/{r['total']:<3d} {r['seconds']:6.1f}s", flush=True)
        write_reports(root, out, results, quiet=True)  # partial results survive an external kill
    write_reports(root, out, results)


def write_reports(root, out, results, quiet=False):
    results = {num: results[num] for num, *_ in TASKS if num in results}
    weight = {num: int(num) for num, *_ in TASKS}
    pct = {k: (v["passed"] / v["total"] if v["total"] else 0.0) for k, v in results.items()}
    plain = round(100 * sum(pct.values()) / len(pct), 1) if pct else 0.0
    wsum = sum(weight[k] for k in pct)
    weighted = round(100 * sum(pct[k] * weight[k] for k in pct) / wsum, 1) if wsum else 0.0
    full = sum(1 for k in pct if pct[k] == 1.0)

    summary = {"root": os.path.relpath(root, os.path.join(os.path.dirname(HERE), "..")), "plain_score": plain, "weighted_score": weighted, "fully_solved": full,
               "tasks": results}
    with open(os.path.join(out, "grade.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    lines = ["# Результат проверки", "",
             f"- Средний балл по задачам: **{plain}%**",
             f"- Взвешенный балл (вес = номер задачи): **{weighted}%**",
             f"- Полностью решено: **{full} из {len(pct)}**", "",
             "| №   | Тесты | %    | Время, с |", "| --- | ----- | ---- | -------- |"]
    for k, v in results.items():
        lines.append(f"| {k}  | {v['passed']}/{v['total']} | {round(100 * pct[k])} | {v['seconds']} |")
    lines += ["", "## Провалы", ""]
    for k, v in results.items():
        if v["fails"]:
            lines.append(f"### {k}")
            lines += [f"- `{x}`" for x in v["fails"][:15]]
            if len(v["fails"]) > 15:
                lines.append(f"- … ещё {len(v['fails']) - 15}")
            lines.append("")
    with open(os.path.join(out, "GRADE.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    if not quiet:
        print(f"\nplain {plain}%  weighted {weighted}%  full {full}/{len(pct)}  -> {out}/GRADE.md")


if __name__ == "__main__":
    main()
