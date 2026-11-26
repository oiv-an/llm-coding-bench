#!/usr/bin/env python3
"""Aggregate results/*/grade.json into results/LEADERBOARD.md and the table block in README.md.

README.md must contain the markers <!-- LEADERBOARD:START --> and <!-- LEADERBOARD:END -->;
everything between them is regenerated. Runs whose folder name ends with "-reference-selftest"
are shown separately (they validate the grader, not a model).
"""
import glob
import json
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RESULTS = os.path.join(ROOT, "results")
README = os.path.join(ROOT, "README.md")
START, END = "<!-- LEADERBOARD:START -->", "<!-- LEADERBOARD:END -->"
TASKS = [f"{i:02d}" for i in range(1, 11)]


def load_runs():
    rows = []
    for f in sorted(glob.glob(os.path.join(RESULTS, "*", "grade.json"))):
        run = os.path.basename(os.path.dirname(f))
        g = json.load(open(f, encoding="utf-8"))
        m = re.match(r"^(\d{8})-(\d{6})-(.+)$", run)
        date = f"{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:]}" if m else ""
        label = m.group(3) if m else run
        per = []
        for k in TASKS:
            t = g["tasks"].get(k)
            per.append(round(100 * t["passed"] / t["total"]) if t and t["total"] else 0)
        rows.append({"run": run, "label": label, "date": date, "weighted": g["weighted_score"],
                     "plain": g["plain_score"], "full": g["fully_solved"], "per": per})
    return rows


def table(rows):
    head = "| # | Модель | Взвеш. % | Средн. % | 100% | " + " | ".join(TASKS) + " | Дата | Детали |"
    sep = "|---|---|---:|---:|:---:|" + "|".join("---:" for _ in TASKS) + "|---|---|"
    out = [head, sep]
    for i, r in enumerate(rows, 1):
        cells = " | ".join(f"**{x}**" if x == 100 else str(x) for x in r["per"])
        out.append(f"| {i} | {r['label']} | **{r['weighted']}** | {r['plain']} | {r['full']}/10 | {cells} | "
                   f"{r['date']} | [GRADE](results/{r['run']}/GRADE.md) |")
    return out


def main():
    rows = load_runs()
    models = [r for r in rows if not r["run"].endswith("reference-selftest")]
    refs = [r for r in rows if r["run"].endswith("reference-selftest")]
    models.sort(key=lambda r: (-r["weighted"], -r["plain"], r["label"]))

    block = table(models)
    if refs:
        last = refs[-1]
        block += ["", f"Контроль грейдера: эталонные решения (`eval/reference`) — {last['weighted']}% "
                      f"([{last['run']}](results/{last['run']}/GRADE.md))."]
    text = "\n".join(block)

    with open(os.path.join(RESULTS, "LEADERBOARD.md"), "w", encoding="utf-8") as fh:
        fh.write("# Таблица результатов\n\nВзвешенный балл: вес задачи = её номер. "
                 "Проценты — доля пройденных скрытых тестов.\n\n" + text.replace("](results/", "](") + "\n")

    if os.path.exists(README):
        readme = open(README, encoding="utf-8").read()
        if START in readme and END in readme:
            pre, rest = readme.split(START, 1)
            _, post = rest.split(END, 1)
            readme = pre + START + "\n" + text + "\n" + END + post
            with open(README, "w", encoding="utf-8") as fh:
                fh.write(readme)
            print("README.md leaderboard updated")
    print(text)


if __name__ == "__main__":
    main()
