#!/usr/bin/env python3
"""Find a minimum-cost valid on-call roster."""

import json
import sys


def solve(problem: dict) -> list[str] | None:
    days = problem["days"]
    people = problem["people"]
    count = len(people)
    default_cost = problem.get("default_cost", 1)
    names = [person["name"] for person in people]
    if len(set(names)) != count or not 1 <= count <= 6 or not 1 <= days <= 21:
        return None
    indices = {name: i for i, name in enumerate(names)}
    forbidden = set()
    for pair in problem.get("forbidden_pairs", []):
        if len(pair) == 2 and pair[0] in indices and pair[1] in indices:
            a, b = indices[pair[0]], indices[pair[1]]
            forbidden.add((a, b)); forbidden.add((b, a))

    minimum = tuple(person.get("min_shifts", 0) for person in people)
    maximum = tuple(person["max_shifts"] for person in people)
    unavailable = [set(person.get("unavailable", [])) for person in people]
    cost = [[person.get("cost", {}).get(str(day), default_cost) for person in people] for day in range(days)]
    allowed = [[i for i in range(count) if day not in unavailable[i] and maximum[i] > 0] for day in range(days)]
    if any(not choices for choices in allowed) or sum(minimum) > days or sum(maximum) < days:
        return None

    suffix_possible = [[0] * count for _ in range(days + 1)]
    for day in range(days - 1, -1, -1):
        for person in range(count):
            suffix_possible[day][person] = suffix_possible[day + 1][person] + int(person in allowed[day])

    # The prior two assignees are included because the adjacency constraint depends on them.
    states = {(None, None, tuple(0 for _ in people)): (0, ())}
    for day in range(days):
        next_states = {}
        for (previous, two_back, counts), (total_cost, schedule) in states.items():
            for person in allowed[day]:
                if person == previous:
                    continue
                if previous is not None and (previous, person) in forbidden:
                    continue
                if counts[person] >= maximum[person]:
                    continue
                new_counts = list(counts)
                new_counts[person] += 1
                new_counts = tuple(new_counts)
                if any(new_counts[i] + suffix_possible[day + 1][i] < minimum[i] for i in range(count)):
                    continue
                new_cost = total_cost + cost[day][person]
                key = (person, previous, new_counts)
                candidate = (new_cost, schedule + (person,))
                old = next_states.get(key)
                if old is None or candidate[0] < old[0]:
                    next_states[key] = candidate
        states = next_states
        if not states:
            return None

    best = None
    for (_, _, counts), (total_cost, schedule) in states.items():
        if any(counts[i] < minimum[i] for i in range(count)):
            continue
        spread = max(counts) - min(counts)
        candidate = (total_cost, spread, schedule)
        if best is None or candidate[:2] < best[:2]:
            best = candidate
    return [names[i] for i in best[2]] if best is not None else None


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python3 roster.py data/problem.json")
    with open(sys.argv[1], encoding="utf-8") as f:
        problem = json.load(f)
    print(json.dumps(solve(problem), ensure_ascii=False))
