"""Checks for roster.solve: brute-force comparison + max-size timing."""
import itertools
import json
import random
import time

from roster import solve


def validate(problem, sched):
    people = {p["name"]: p for p in problem["people"]}
    days = problem["days"]
    assert len(sched) == days
    counts = {name: 0 for name in people}
    forbidden = {frozenset(pair) for pair in problem.get("forbidden_pairs", [])}
    for d, name in enumerate(sched):
        p = people[name]
        assert d not in p.get("unavailable", [])
        counts[name] += 1
        if d > 0:
            prev = sched[d - 1]
            assert prev != name
            assert frozenset((prev, name)) not in forbidden
    for name, p in people.items():
        assert counts[name] <= p["max_shifts"]
        assert counts[name] >= p.get("min_shifts", 0)
    default = problem.get("default_cost", 1)
    cost = sum(people[n].get("cost", {}).get(str(d), default)
               for d, n in enumerate(sched))
    spread = max(counts.values()) - min(counts.values())
    return cost, spread


def brute(problem):
    people = problem["people"]
    names = [p["name"] for p in people]
    best = None
    for sched in itertools.product(names, repeat=problem["days"]):
        try:
            cs = validate(problem, sched)
        except AssertionError:
            continue
        if best is None or cs < best:
            best = cs
    return best


rng = random.Random(42)
cases = 0
for trial in range(60):
    n = rng.randint(1, 3)
    days = rng.randint(1, 7)
    people = []
    for i in range(n):
        p = {"name": f"P{i}", "max_shifts": rng.randint(0, days)}
        if rng.random() < 0.5:
            p["min_shifts"] = rng.randint(0, p["max_shifts"])
        if rng.random() < 0.5:
            p["unavailable"] = rng.sample(range(days), rng.randint(0, days // 2))
        if rng.random() < 0.6:
            p["cost"] = {str(d): rng.randint(0, 4)
                         for d in range(days) if rng.random() < 0.5}
        people.append(p)
    problem = {"days": days, "people": people,
               "default_cost": rng.randint(0, 3)}
    if n >= 2 and rng.random() < 0.5:
        problem["forbidden_pairs"] = [rng.sample([p["name"] for p in people], 2)]
    expected = brute(problem)
    got = solve(problem)
    if expected is None:
        assert got is None, (problem, got)
    else:
        assert got is not None, problem
        cs = validate(problem, got)
        assert cs == expected, (problem, cs, expected)
    cases += 1
print(f"brute-force comparison OK ({cases} random cases)")

# sample problem
with open("data/problem.json", encoding="utf-8") as f:
    problem = json.load(f)
t0 = time.time()
sched = solve(problem)
dt = time.time() - t0
assert sched is not None
cs = validate(problem, sched)
print(f"sample: cost={cs[0]} spread={cs[1]} time={dt:.3f}s -> {sched}")

# max size: 21 days, 6 people, costs, forbidden pairs, min shifts
people = []
for i in range(6):
    people.append({
        "name": f"W{i}",
        "max_shifts": 6,
        "min_shifts": 2,
        "unavailable": rng.sample(range(21), 3),
        "cost": {str(d): rng.randint(0, 9) for d in range(21) if rng.random() < 0.4},
    })
big = {"days": 21, "people": people, "default_cost": 3,
       "forbidden_pairs": [["W0", "W1"], ["W2", "W3"], ["W4", "W5"]]}
t0 = time.time()
sched = solve(big)
dt = time.time() - t0
print(f"max-size: time={dt:.3f}s result={'None' if sched is None else 'schedule'}")
assert dt < 10, f"too slow: {dt}"
if sched is not None:
    cs = validate(big, sched)
    print(f"max-size: cost={cs[0]} spread={cs[1]}")

# impossible: one person, two days (no consecutive)
assert solve({"days": 2, "people": [{"name": "A", "max_shifts": 2}]}) is None
# impossible: min shifts unreachable
assert solve({"days": 2, "people": [
    {"name": "A", "max_shifts": 1}, {"name": "B", "max_shifts": 1, "min_shifts": 0},
    {"name": "C", "max_shifts": 0, "min_shifts": 1}]}) is None
# trivial single day
assert solve({"days": 1, "people": [{"name": "A", "max_shifts": 1}]}) == ["A"]
# spread tie-break: 2 days, A cheap both days but cannot consecutive;
# A,B available: cost forces A day0, B day1
r = solve({"days": 2, "people": [
    {"name": "A", "max_shifts": 2, "cost": {"0": 0, "1": 0}},
    {"name": "B", "max_shifts": 2, "cost": {"0": 5, "1": 1}}],
    "default_cost": 1})
assert r == ["A", "B"], r
print("roster checks OK")
