import itertools
import json
import os
import random
import subprocess
import sys
import time

from _h import check, eq, fatal, finish, load_module, task_dir

try:
    m = load_module("roster.py", "roster_under_test")
except Exception as e:  # noqa: BLE001
    fatal(f"import roster.py failed: {e}", 1)


def norm(p):
    people = p["people"]
    n = len(people)
    names = [x["name"] for x in people]
    idx = {nm: i for i, nm in enumerate(names)}
    dc = p.get("default_cost", 1)
    bad = [[i == j for j in range(n)] for i in range(n)]
    for a, b in p.get("forbidden_pairs", []):
        bad[idx[a]][idx[b]] = bad[idx[b]][idx[a]] = True
    return dict(
        days=p["days"], n=n, names=names, idx=idx,
        mx=[x["max_shifts"] for x in people], mn=[x.get("min_shifts", 0) for x in people],
        unav=[set(x.get("unavailable", [])) for x in people],
        cost=[[(x.get("cost") or {}).get(str(d), dc) for d in range(p["days"])] for x in people], bad=bad)


def validate(p, sol):
    """Return (cost, spread) or error string."""
    q = norm(p)
    if not isinstance(sol, list) or len(sol) != q["days"]:
        return f"bad shape {sol!r}"
    cnt = [0] * q["n"]
    total = 0
    prev = None
    for d, nm in enumerate(sol):
        if nm not in q["idx"]:
            return f"unknown name {nm!r}"
        i = q["idx"][nm]
        if d in q["unav"][i]:
            return f"{nm} unavailable on day {d}"
        if prev is not None and q["bad"][prev][i]:
            return f"forbidden adjacency on days {d - 1},{d}"
        cnt[i] += 1
        total += q["cost"][i][d]
        prev = i
    for i in range(q["n"]):
        if not q["mn"][i] <= cnt[i] <= q["mx"][i]:
            return f"{q['names'][i]} has {cnt[i]} shifts"
    return total, max(cnt) - min(cnt)


def optimum(p):
    """Independent exact optimum: DP over (day, last, counts)."""
    q = norm(p)
    n, days = q["n"], q["days"]
    # forward DP storing best cost per (last, counts); spread decided at end
    layer = {(-1, (0,) * n): 0}
    for d in range(days):
        rem = days - d - 1
        nxt = {}
        for (last, counts), c in layer.items():
            for i in range(n):
                if (last >= 0 and q["bad"][last][i]) or d in q["unav"][i] or counts[i] >= q["mx"][i]:
                    continue
                nc = counts[:i] + (counts[i] + 1,) + counts[i + 1:]
                need = sum(max(0, q["mn"][k] - nc[k]) for k in range(n))
                if need > rem:
                    continue
                v = c + q["cost"][i][d]
                key = (i, nc)
                if key not in nxt or v < nxt[key]:
                    nxt[key] = v
        layer = nxt
    best = None
    for (last, counts), c in layer.items():
        if any(counts[k] < q["mn"][k] for k in range(n)):
            continue
        s = (c, max(counts) - min(counts))
        if best is None or s < best:
            best = s
    return best


def brute(p):
    q = norm(p)
    best = None
    for combo in itertools.product(range(q["n"]), repeat=q["days"]):
        r = validate(p, [q["names"][i] for i in combo])
        if isinstance(r, tuple) and (best is None or r < best):
            best = r
    return best


RUNNER = (
    "import json, sys, importlib.util\n"
    "spec = importlib.util.spec_from_file_location('r', sys.argv[1])\n"
    "mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)\n"
    "print('@@SOL@@' + json.dumps(mod.solve(json.loads(sys.stdin.read())), ensure_ascii=False))\n"
)


TIMEOUTS = [0]


def solve_isolated(p, limit):
    """Run solve() in a child process with a hard timeout (a hung solve must not block the grader).
    After 3 timeouts the remaining cases fail immediately to keep total grading time bounded."""
    if TIMEOUTS[0] >= 3:
        raise AssertionError("skipped: solve already timed out 3 times")
    try:
        pr = subprocess.run([sys.executable, "-c", RUNNER, os.path.join(task_dir(), "roster.py")],
                            input=json.dumps(p, ensure_ascii=False), capture_output=True, text=True,
                            timeout=limit + 2, cwd=task_dir())
    except subprocess.TimeoutExpired:
        TIMEOUTS[0] += 1
        raise AssertionError(f"too slow: > {limit}s")
    if "@@SOL@@" not in pr.stdout:
        raise AssertionError(f"solve crashed: {pr.stderr.strip()[-200:]}")
    return json.loads(pr.stdout.rsplit("@@SOL@@", 1)[1])


def judge(p, limit=10.0, exp=None):
    t = time.time()
    sol = solve_isolated(p, limit)
    dt = time.time() - t
    if dt > limit + 1.5:
        return f"too slow: {dt:.1f}s"
    exp = optimum(p) if exp is None else exp
    if exp is None:
        return eq(sol, None)
    if sol is None:
        return f"returned None, optimum is {exp}"
    r = validate(p, sol)
    if isinstance(r, str):
        return r
    return eq(r, exp)


SAMPLE = json.load(open(os.path.join(task_dir(), "data", "problem.json"), encoding="utf-8"))
check("sample problem", lambda: judge(SAMPLE))


def cli():
    pr = subprocess.run([sys.executable, os.path.join(task_dir(), "roster.py"),
                         os.path.join(task_dir(), "data", "problem.json")],
                        capture_output=True, text=True, timeout=30)
    sol = json.loads(pr.stdout)
    r = validate(SAMPLE, sol)
    return eq(r, optimum(SAMPLE)) if not isinstance(r, str) else r


check("CLI", cli)

# infeasible cases
check("one person two days", lambda: judge({"days": 2, "people": [{"name": "A", "max_shifts": 5}]}, exp=None))
check("one person one day", lambda: judge({"days": 1, "people": [{"name": "A", "max_shifts": 1}]}))
check("min too large", lambda: judge({"days": 3, "people": [{"name": "A", "max_shifts": 3, "min_shifts": 2},
                                                           {"name": "B", "max_shifts": 3, "min_shifts": 2}]},
                                     exp=None))
check("forbidden pair blocks all", lambda: judge({"days": 3, "people": [{"name": "A", "max_shifts": 3},
                                                                       {"name": "B", "max_shifts": 3}],
                                                 "forbidden_pairs": [["B", "A"]]}, exp=None))

# spread tie-break: cost equal everywhere, min spread must be achieved incl. zero-shift people
check("spread incl. idle person", lambda: judge({"days": 6, "people": [
    {"name": "A", "max_shifts": 6}, {"name": "B", "max_shifts": 6}, {"name": "C", "max_shifts": 6}]}))
check("cost beats spread", lambda: judge({"days": 4, "people": [
    {"name": "A", "max_shifts": 4, "cost": {"1": 5, "3": 5}}, {"name": "B", "max_shifts": 4},
    {"name": "C", "max_shifts": 4, "cost": {"0": 0, "2": 0}}], "default_cost": 3}))
check("zero default cost", lambda: judge({"days": 5, "people": [
    {"name": "A", "max_shifts": 3}, {"name": "B", "max_shifts": 3, "unavailable": [0, 1]}], "default_cost": 0}))

rnd = random.Random(2026)


def rand_problem(days, n, dens=0.15, rnd=rnd):
    people = []
    for i in range(n):
        mx = rnd.randint(max(1, days // n), days // 2 + 2)
        mn = rnd.randint(0, max(0, min(mx, days // n - 1)))
        un = sorted(rnd.sample(range(days), k=int(days * dens * rnd.random())))
        cost = {str(d): rnd.randint(0, 9) for d in rnd.sample(range(days), k=days // 2)}
        people.append({"name": f"P{i}", "max_shifts": mx, "min_shifts": mn, "unavailable": un, "cost": cost})
    pairs = []
    for _ in range(rnd.randint(0, 2)):
        a, b = rnd.sample(range(n), 2)
        pairs.append([f"P{a}", f"P{b}"])
    return {"days": days, "people": people, "default_cost": rnd.randint(0, 4), "forbidden_pairs": pairs}


for k in range(6):
    p = rand_problem(rnd.randint(4, 7), rnd.randint(2, 3))
    check(f"random small vs brute #{k}", lambda p=p: judge(p, exp=brute(p)))
for k in range(6):
    p = rand_problem(rnd.randint(10, 16), rnd.randint(3, 5))
    check(f"random medium #{k}", lambda p=p: judge(p))
for k in range(4):
    p = rand_problem(21, 6, dens=0.1)
    check(f"random max size #{k}", lambda p=p: judge(p))


def max_uniform():
    p = {"days": 21, "people": [{"name": f"N{i}", "max_shifts": 21} for i in range(6)]}
    return judge(p)


check("max size uniform", max_uniform)
finish()
