import itertools
import json
import random
import time

from roster import solve


def evaluate(problem, sched):
    people = problem["people"]
    names = [p["name"] for p in people]
    dc = problem.get("default_cost", 1)
    forb = {frozenset(p) for p in problem.get("forbidden_pairs", [])}
    cost = 0
    for d, nm in enumerate(sched):
        p = people[names.index(nm)]
        if d in p.get("unavailable", []):
            return None
        if d and (sched[d - 1] == nm or frozenset((sched[d - 1], nm)) in forb):
            return None
        cost += p.get("cost", {}).get(str(d), dc)
    counts = [sched.count(nm) for nm in names]
    for p, c in zip(people, counts):
        if c > p["max_shifts"] or c < p.get("min_shifts", 0):
            return None
    return cost, max(counts) - min(counts)


def brute(problem):
    names = [p["name"] for p in problem["people"]]
    best = None
    for s in itertools.product(names, repeat=problem["days"]):
        r = evaluate(problem, list(s))
        if r is not None and (best is None or r < best):
            best = r
    return best


def rand_problem(days, n):
    names = [f"P{i}" for i in range(n)]
    people = []
    for nm in names:
        p = {"name": nm, "max_shifts": random.randint(0, days)}
        if random.random() < 0.5:
            p["min_shifts"] = random.randint(0, 3)
        if random.random() < 0.5:
            p["unavailable"] = random.sample(range(days), random.randint(0, days // 2))
        if random.random() < 0.7:
            p["cost"] = {str(d): random.randint(0, 5) for d in random.sample(range(days), random.randint(0, days))}
        people.append(p)
    pr = {"days": days, "people": people, "default_cost": random.randint(0, 3)}
    if n >= 2 and random.random() < 0.6:
        pr["forbidden_pairs"] = [random.sample(names, 2) for _ in range(random.randint(1, 2))]
    return pr


random.seed(7)
for it in range(400):
    pr = rand_problem(random.randint(1, 7), random.randint(1, 4))
    exp = brute(pr)
    got = solve(pr)
    if exp is None:
        assert got is None, (pr, got)
    else:
        assert got is not None and evaluate(pr, got) == exp, (pr, got, exp, evaluate(pr, got) if got else None)

with open("data/problem.json", encoding="utf-8") as f:
    pr = json.load(f)
s = solve(pr)
print(s, evaluate(pr, s))

worst = {"days": 21, "people": [{"name": f"P{i}", "max_shifts": 21} for i in range(6)]}
t = time.time()
s = solve(worst)
print("worst", round(time.time() - t, 2), "s", evaluate(worst, s))
random.seed(3)
mx = 0
for _ in range(5):
    pr = rand_problem(21, 6)
    for p in pr["people"]:
        p["max_shifts"] = 21
        p.pop("unavailable", None)
    t = time.time()
    solve(pr)
    mx = max(mx, time.time() - t)
print("random max", round(mx, 2), "s")
print("ok")
