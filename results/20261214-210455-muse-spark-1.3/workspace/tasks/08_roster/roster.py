"""Task 08: optimal duty roster with constraints.

solve(problem) -> list[str] | None
"""

import json
import sys


def solve(problem):
    days = problem["days"]
    people = problem["people"]
    default_cost = problem.get("default_cost", 1)
    forbidden_pairs = problem.get("forbidden_pairs", [])

    n_people = len(people)
    idx_to_name = [p["name"] for p in people]
    name_to_idx = {p["name"]: i for i, p in enumerate(people)}
    max_shifts = [p["max_shifts"] for p in people]
    min_shifts = [p.get("min_shifts", 0) for p in people]
    unavailable = [set(p.get("unavailable", [])) for p in people]
    cost = [p.get("cost", {}) for p in people]

    # valid persons per day
    valid = {}
    for d in range(days):
        valid[d] = [i for i in range(n_people) if d not in unavailable[i]]

    # conflict set (symmetric)
    conflict = set()
    for a, b in forbidden_pairs:
        ia, ib = name_to_idx[a], name_to_idx[b]
        conflict.add((ia, ib))
        conflict.add((ib, ia))

    best_score = None   # (total_cost, spread)
    best_schedule = None
    counts = [0] * n_people

    def dfs(day, schedule, current_cost):
        nonlocal best_score, best_schedule

        if day == days:
            for i in range(n_people):
                if counts[i] < min_shifts[i] or counts[i] > max_shifts[i]:
                    return
            spread = max(counts) - min(counts)
            score = (current_cost, spread)
            if best_score is None or score < best_score:
                best_score = score
                best_schedule = schedule[:]
            return

        for pi in valid[day]:
            if day > 0:
                prev = schedule[day - 1]
                if prev == idx_to_name[pi]:
                    continue
                if (name_to_idx[prev], pi) in conflict:
                    continue
            c = cost[pi].get(str(day), default_cost)
            remaining = days - day - 1
            min_possible = current_cost + c + remaining * default_cost
            if best_score is not None and min_possible > best_score[0]:
                continue
            counts[pi] += 1
            schedule[day] = idx_to_name[pi]
            dfs(day + 1, schedule, current_cost + c)
            counts[pi] -= 1
            schedule[day] = ""

    dfs(0, [""] * days, 0)
    return best_schedule


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        problem = json.load(f)
    result = solve(problem)
    print(json.dumps(result, ensure_ascii=False))
