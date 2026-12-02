#!/usr/bin/env python3
"""Optimal duty roster via dynamic programming."""

import json
import sys


def solve(problem: dict):
    days = int(problem["days"])
    people = problem["people"]
    names = [person["name"] for person in people]
    n = len(people)
    default_cost = int(problem.get("default_cost", 1))
    forbidden = {
        (a, b) for a, b in problem.get("forbidden_pairs", [])
    } | {(b, a) for a, b in problem.get("forbidden_pairs", [])}

    max_shifts = []
    min_shifts = []
    unavailable = []
    costs = []
    for person in people:
        max_shifts.append(int(person["max_shifts"]))
        min_shifts.append(int(person.get("min_shifts", 0)))
        unavailable.append(set(person.get("unavailable", [])))
        raw_cost = person.get("cost", {}) or {}
        person_cost = {}
        for key, value in raw_cost.items():
            person_cost[int(key)] = int(value)
        costs.append(person_cost)

    def day_cost(person_index, day):
        return costs[person_index].get(day, default_cost)

    # State: (last_person, counts_tuple) -> (total_cost, path_tuple)
    states = {(-1, (0,) * n): (0, ())}
    for day in range(days):
        next_states = {}
        for (last, counts), (cost_so_far, path) in states.items():
            for person in range(n):
                if person == last:
                    continue
                if day in unavailable[person]:
                    continue
                if counts[person] >= max_shifts[person]:
                    continue
                if last >= 0 and (names[last], names[person]) in forbidden:
                    continue
                new_counts = list(counts)
                new_counts[person] += 1
                new_counts = tuple(new_counts)
                new_cost = cost_so_far + day_cost(person, day)
                key = (person, new_counts)
                existing = next_states.get(key)
                if existing is None or new_cost < existing[0]:
                    next_states[key] = (new_cost, path + (person,))
        states = next_states
        if not states:
            return None

    best = None
    for (last, counts), (cost_value, path) in states.items():
        if any(counts[i] < min_shifts[i] for i in range(n)):
            continue
        spread = max(counts) - min(counts)
        candidate = (cost_value, spread)
        if best is None or candidate < best[0]:
            best = (candidate, path)

    if best is None:
        return None
    return [names[index] for index in best[1]]


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        problem = json.load(f)
    result = solve(problem)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()