#!/usr/bin/env python3
import json
import sys
from functools import lru_cache


def solve(problem):
    days = problem.get("days", 0)
    people = problem.get("people", [])
    default_cost = problem.get("default_cost", 1)
    forbidden = set()
    for a, b in problem.get("forbidden_pairs", []):
        forbidden.add((a, b))
        forbidden.add((b, a))

    names = [p["name"] for p in people]
    idx = {n: i for i, n in enumerate(names)}
    max_shifts = [p.get("max_shifts", 0) for p in people]
    min_shifts = [p.get("min_shifts", 0) for p in people]
    unavailable = [set(p.get("unavailable", [])) for p in people]
    cost_map = [p.get("cost", {}) for p in people]

    cost = [[default_cost] * days for _ in range(len(people))]
    for i, cm in enumerate(cost_map):
        for dk, v in cm.items():
            d = int(dk)
            if 0 <= d < days:
                cost[i][d] = v

    INF = 10**18
    best_cost = INF
    best_diff = INF
    best_assign = None

    order = list(range(days))

    def backtrack(d, assign, shift_counts, total_cost, prev_person):
        nonlocal best_cost, best_diff, best_assign
        if d == days:
            diff = max(shift_counts) - min(shift_counts)
            if total_cost < best_cost or (total_cost == best_cost and diff < best_diff):
                best_cost = total_cost
                best_diff = diff
                best_assign = assign[:]
            return

        candidates = []
        for i in range(len(people)):
            if d in unavailable[i]:
                continue
            if shift_counts[i] >= max_shifts[i]:
                continue
            if prev_person is not None and (names[prev_person], names[i]) in forbidden:
                continue
            candidates.append((cost[i][d], i))
        candidates.sort()

        for c, i in candidates:
            assign.append(names[i])
            shift_counts[i] += 1
            backtrack(d + 1, assign, shift_counts, total_cost + c, i)
            shift_counts[i] -= 1
            assign.pop()

    backtrack(0, [], [0] * len(people), 0, None)
    return best_assign


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 roster.py data/problem.json")
    with open(sys.argv[1], encoding="utf-8") as f:
        problem = json.load(f)
    result = solve(problem)
    print(json.dumps(result))
