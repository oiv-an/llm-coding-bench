#!/usr/bin/env python3
import json
import sys
from collections import defaultdict


def solve(problem: dict) -> list | None:
    days = problem["days"]
    people = problem["people"]
    default_cost = problem.get("default_cost", 1)
    forbidden = set()
    for a, b in problem.get("forbidden_pairs", []):
        forbidden.add((a, b))
        forbidden.add((b, a))

    names = [p["name"] for p in people]
    idx = {n: i for i, n in enumerate(names)}
    max_shifts = [p.get("max_shifts", days) for p in people]
    min_shifts = [p.get("min_shifts", 0) for p in people]
    unavailable = [set(p.get("unavailable", [])) for p in people]
    cost = [defaultdict(lambda: default_cost) for _ in people]
    for i, p in enumerate(people):
        for d_str, c in p.get("cost", {}).items():
            cost[i][int(d_str)] = c

    best = None
    best_cost = None
    best_diff = None

    assignment = [-1] * days
    counts = [0] * len(people)
    cur_cost = 0

    def backtrack(d):
        nonlocal best, best_cost, best_diff, cur_cost
        if d == days:
            diff = max(counts) - min(counts)
            if best is None or cur_cost < best_cost or (cur_cost == best_cost and diff < best_diff):
                best = assignment[:]
                best_cost = cur_cost
                best_diff = diff
            return
        if best is not None and cur_cost > best_cost:
            return
        for i in range(len(people)):
            if d in unavailable[i]:
                continue
            if counts[i] >= max_shifts[i]:
                continue
            if d > 0 and assignment[d - 1] == i:
                continue
            if d > 0 and (names[assignment[d - 1]], names[i]) in forbidden:
                continue
            assignment[d] = i
            counts[i] += 1
            cur_cost += cost[i][d]
            backtrack(d + 1)
            cur_cost -= cost[i][d]
            counts[i] -= 1
            assignment[d] = -1

    backtrack(0)

    if best is None:
        return None
    return [names[i] for i in best]


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python3 roster.py data/problem.json", file=sys.stderr)
        sys.exit(1)
    with open(sys.argv[1], encoding="utf-8") as f:
        problem = json.load(f)
    result = solve(problem)
    print(json.dumps(result, ensure_ascii=False))
