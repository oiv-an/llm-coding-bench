import json
import os
import random
import subprocess
import sys
import time
from roster import solve


def validate_and_score(problem, sched):
    days = problem["days"]
    people = problem["people"]
    default_cost = problem.get("default_cost", 1)
    by_name = {p["name"]: p for p in people}
    forbidden = set()
    for a, b in problem.get("forbidden_pairs", []):
        forbidden.add((a, b))
        forbidden.add((b, a))

    assert isinstance(sched, list) and len(sched) == days
    counts = {p["name"]: 0 for p in people}
    total_cost = 0
    for d, name in enumerate(sched):
        assert name in by_name
        p = by_name[name]
        assert d not in p.get("unavailable", [])
        if d > 0:
            assert sched[d - 1] != name, "Consecutive days!"
            assert (sched[d - 1], name) not in forbidden, "Forbidden pair!"
        counts[name] += 1
        c = p.get("cost", {}).get(str(d), default_cost)
        total_cost += c

    for p in people:
        cnt = counts[p["name"]]
        assert cnt >= p.get("min_shifts", 0)
        assert cnt <= p["max_shifts"]

    spread = max(counts.values()) - min(counts.values())
    return total_cost, spread


def brute_force_best(problem):
    days = problem["days"]
    people = problem["people"]
    n = len(people)
    default_cost = problem.get("default_cost", 1)
    names = [p["name"] for p in people]
    idx = {name: i for i, name in enumerate(names)}
    unavail = [set(p.get("unavailable", [])) for p in people]
    min_s = [p.get("min_shifts", 0) for p in people]
    max_s = [p["max_shifts"] for p in people]
    costs = [
        [p.get("cost", {}).get(str(d), default_cost) for d in range(days)]
        for p in people
    ]
    forb = set()
    for a, b in problem.get("forbidden_pairs", []):
        if a in idx and b in idx:
            forb.add((idx[a], idx[b]))
            forb.add((idx[b], idx[a]))

    best = None
    counts = [0] * n

    def rec(d, prev, cost):
        nonlocal best
        if best is not None and cost > best[0]:
            return
        if d == days:
            for i in range(n):
                if counts[i] < min_s[i]:
                    return
            sp = max(counts) - min(counts)
            cand = (cost, sp)
            if best is None or cand < best:
                best = cand
            return
        for i in range(n):
            if i == prev or d in unavail[i] or counts[i] >= max_s[i]:
                continue
            if prev != -1 and (prev, i) in forb:
                continue
            counts[i] += 1
            rec(d + 1, i, cost + costs[i][d])
            counts[i] -= 1

    rec(0, -1, 0)
    return best


def test_sample_and_cli():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    prob_path = os.path.join(base_dir, "data", "problem.json")
    with open(prob_path, "r", encoding="utf-8") as f:
        prob = json.load(f)

    t0 = time.perf_counter()
    res = solve(prob)
    dt = time.perf_counter() - t0
    assert res is not None
    cost, spread = validate_and_score(prob, res)
    print(f"Sample problem.json: cost={cost}, spread={spread}, time={dt*1000:.1f}ms, sched={res}")

    proc = subprocess.run(
        [sys.executable, os.path.join(base_dir, "roster.py"), prob_path],
        capture_output=True,
        text=True,
        check=True,
    )
    cli_res = json.loads(proc.stdout)
    assert cli_res == res


def test_vs_brute_force():
    rng = random.Random(42)
    for trial in range(80):
        days = rng.randint(1, 8)
        n = rng.randint(1, 4)
        people = []
        for i in range(n):
            mx = rng.randint(0, days)
            mn = rng.randint(0, min(mx, 3)) if rng.random() < 0.6 else 0
            unav = [d for d in range(days) if rng.random() < 0.2]
            c_map = {str(d): rng.randint(0, 5) for d in range(days) if rng.random() < 0.4}
            people.append(
                {
                    "name": f"P{i}",
                    "max_shifts": mx,
                    "min_shifts": mn,
                    "unavailable": unav,
                    "cost": c_map,
                }
            )
        forb = []
        if n >= 2 and rng.random() < 0.5:
            a, b = rng.sample(range(n), 2)
            forb.append([f"P{a}", f"P{b}"])
        prob = {
            "days": days,
            "people": people,
            "default_cost": rng.randint(0, 3),
            "forbidden_pairs": forb,
        }
        expected = brute_force_best(prob)
        got = solve(prob)
        if expected is None:
            assert got is None, f"Trial {trial}: expected None, got {got}"
        else:
            assert got is not None, f"Trial {trial}: expected {expected}, got None"
            score = validate_and_score(prob, got)
            assert score == expected, f"Trial {trial}: expected {expected}, got {score}"
    print("Brute-force cross-check (80 random instances): PASSED")


def test_max_size_benchmarks():
    rng = random.Random(12345)

    # 1. Random costs, 21 days, 6 people
    people1 = [
        {
            "name": f"P{i}",
            "max_shifts": 6,
            "min_shifts": 2,
            "unavailable": rng.sample(range(21), 3),
            "cost": {str(d): rng.randint(0, 10) for d in range(21)},
        }
        for i in range(6)
    ]
    p1 = {"days": 21, "people": people1, "default_cost": 5, "forbidden_pairs": [["P0", "P1"], ["P2", "P3"]]}
    t0 = time.perf_counter()
    r1 = solve(p1)
    dt1 = time.perf_counter() - t0
    assert r1 is not None
    c1, s1 = validate_and_score(p1, r1)
    print(f"Max benchmark 1 (random 21x6): cost={c1}, spread={s1}, time={dt1:.3f}s")
    assert dt1 < 5.0

    # 2. All equal costs, unconstrained max_shifts=21
    p2 = {
        "days": 21,
        "people": [{"name": f"P{i}", "max_shifts": 21} for i in range(6)],
        "default_cost": 1,
    }
    t0 = time.perf_counter()
    r2 = solve(p2)
    dt2 = time.perf_counter() - t0
    assert r2 is not None
    c2, s2 = validate_and_score(p2, r2)
    assert c2 == 21 and s2 == 1
    print(f"Max benchmark 2 (uniform 21x6): cost={c2}, spread={s2}, time={dt2:.3f}s")
    assert dt2 < 5.0

    # 3. Adversarial: all zero costs except day 20 expensive for P0..P4, P5 has max_shifts=1 and cheap day 20
    # plus P5 has 0 cost on days 0..19 too (so greedy/beam might waste P5 early, forcing DP search!)
    people3 = [
        {"name": f"P{i}", "max_shifts": 11, "cost": {"20": 100}} for i in range(5)
    ] + [{"name": "P5", "max_shifts": 1, "cost": {"20": 0}}]
    p3 = {"days": 21, "people": people3, "default_cost": 0}
    t0 = time.perf_counter()
    r3 = solve(p3)
    dt3 = time.perf_counter() - t0
    assert r3 is not None
    c3, s3 = validate_and_score(p3, r3)
    assert c3 == 0 and s3 == 3, f"Got c3={c3}, s3={s3}"
    print(f"Max benchmark 3 (adversarial 21x6): cost={c3}, spread={s3}, time={dt3:.3f}s")
    assert dt3 < 5.0

    # 4. Infeasible 21x6 (hard infeasibility: forbidden graph + min/max)
    # Two cliques of size 3 that cannot transition except through P5 who has max_shifts=1,
    # Wait: P0..P4 all mutually forbidden except to P5, and P5 max_shifts=2 -> impossible for 21 days!
    people4 = [{"name": f"P{i}", "max_shifts": 10} for i in range(5)] + [{"name": "P5", "max_shifts": 2}]
    forb4 = [[f"P{i}", f"P{j}"] for i in range(5) for j in range(i + 1, 5)]
    p4 = {"days": 21, "people": people4, "forbidden_pairs": forb4}
    t0 = time.perf_counter()
    r4 = solve(p4)
    dt4 = time.perf_counter() - t0
    assert r4 is None
    print(f"Max benchmark 4 (infeasible 21x6): None, time={dt4:.3f}s")
    assert dt4 < 5.0

    # 5. All costs 0 except small random {0,1} noise, unconstrained max_shifts=11, 21x6
    people5 = [
        {"name": f"P{i}", "max_shifts": 11, "cost": {str(d): rng.randint(0, 1) for d in range(21)}}
        for i in range(6)
    ]
    p5 = {"days": 21, "people": people5, "default_cost": 0}
    t0 = time.perf_counter()
    r5 = solve(p5)
    dt5 = time.perf_counter() - t0
    assert r5 is not None
    c5, s5 = validate_and_score(p5, r5)
    print(f"Max benchmark 5 (binary cost 21x6): cost={c5}, spread={s5}, time={dt5:.3f}s")
    assert dt5 < 5.0


if __name__ == "__main__":
    test_sample_and_cli()
    test_vs_brute_force()
    test_max_size_benchmarks()
    print("Task 08: ALL TESTS PASSED")
