import json
import sys


def solve(problem):
    days = problem["days"]
    people = problem["people"]
    n = len(people)
    names = [p["name"] for p in people]
    index = {name: i for i, name in enumerate(names)}
    max_shifts = [p.get("max_shifts", 0) for p in people]
    min_shifts = [p.get("min_shifts", 0) for p in people]
    unavailable = [set(p.get("unavailable", [])) for p in people]
    default_cost = problem.get("default_cost", 1)
    cost_maps = []
    for p in people:
        cm = {}
        for k, v in p.get("cost", {}).items():
            cm[int(k)] = v
        cost_maps.append(cm)

    def day_cost(i, d):
        return cost_maps[i].get(d, default_cost)

    forbidden = set()
    for a, b in problem.get("forbidden_pairs", []):
        ia, ib = index[a], index[b]
        forbidden.add(frozenset((ia, ib)))

    def forbidden_adj(i, j):
        if i == -1 or j == -1:
            return False
        return frozenset((i, j)) in forbidden

    # DP
    # state: (last_person, counts_tuple) ; value: (cost, parent_state_key or None, person_this_day)
    # dp is dict for current day
    # Day 0
    dp = {}
    # parent map overall: key state (day,last,counts) -> parent key (day-1,last,counts) or None
    parent = {}
    state_key0 = None
    for i in range(n):
        if 0 in unavailable[i]:
            continue
        if max_shifts[i] < 1:
            continue
        counts = [0] * n
        counts[i] = 1
        counts_t = tuple(counts)
        key = (0, i, counts_t)
        c = day_cost(i, 0)
        dp[key] = c
        parent[key] = None
    # store per-day dicts
    dp_per_day = [dp]
    for d in range(1, days):
        new_dp = {}
        for (prev_last, prev_counts), prev_cost in []: # placeholder
            pass
        # iterate over prev states
        for prev_key, prev_cost in list(dp_per_day[-1].items()):
            # prev_key is (day-1,last,counts)
            prev_last = prev_key[1]
            prev_counts = prev_key[2]
            for j in range(n):
                if d in unavailable[j]:
                    continue
                if prev_counts[j] + 1 > max_shifts[j]:
                    continue
                if j == prev_last:
                    continue  # no consecutive same person (also covered by self forbidden? rule nobody two days)
                if forbidden_adj(prev_last, j):
                    continue
                new_counts = list(prev_counts)
                new_counts[j] += 1
                new_counts_t = tuple(new_counts)
                key = (d, j, new_counts_t)
                cost = prev_cost + day_cost(j, d)
                if key not in new_dp or cost < new_dp[key]:
                    new_dp[key] = cost
                    parent[key] = (prev_key)
        dp_per_day.append(new_dp)
        if not new_dp:
            return None

    last_day = days - 1
    # find final states with min cost and min range among min_shifts satisfied
    final_candidates = []
    for key, cost in dp_per_day[last_day].items():
        counts = key[2]
        ok = all(counts[i] >= min_shifts[i] for i in range(n))
        if not ok:
            continue
        rng = max(counts) - min(counts)
        final_candidates.append((cost, rng, key))
    if not final_candidates:
        return None
    # min cost, then min range
    final_candidates.sort(key=lambda x: (x[0], x[1]))
    best_key = final_candidates[0][2]
    # reconstruct
    result = [None] * days
    cur = best_key
    for d in range(days - 1, -1, -1):
        result[d] = names[cur[1]]
        cur = parent[cur]
    return result


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        problem = json.load(f)
    res = solve(problem)
    print(json.dumps(res, ensure_ascii=False) if res is not None else "null")


if __name__ == "__main__":
    main()