import json
import sys
from functools import lru_cache


def solve(problem):
    days = problem["days"]
    people = problem["people"]
    n = len(people)
    names = [p["name"] for p in people]
    name_to_idx = {name: i for i, name in enumerate(names)}
    max_shifts = [p.get("max_shifts", 0) for p in people]
    min_shifts = [p.get("min_shifts", 0) for p in people]
    unavailable = [set(p.get("unavailable", [])) for p in people]
    default_cost = problem.get("default_cost", 1)
    # cost matrix
    cost = []
    for p in people:
        c = p.get("cost", {})
        row = []
        for d in range(days):
            row.append(c.get(str(d), default_cost))
        cost.append(row)
    forbidden = set()
    for a, b in problem.get("forbidden_pairs", []):
        if a in name_to_idx and b in name_to_idx:
            i, j = name_to_idx[a], name_to_idx[b]
            forbidden.add((i, j))
            forbidden.add((j, i))

    INF = None

    from functools import lru_cache

    @lru_cache(maxsize=None)
    def dp(d, last, counts):
        # returns (cost, spread) best for days d..end given counts so far
        if d == days:
            # validate min/max
            for i in range(n):
                if not (min_shifts[i] <= counts[i] <= max_shifts[i]):
                    return None
            spread = max(counts) - min(counts) if n else 0
            return (0, spread)
        best = None  # (cost, spread)
        for p in range(n):
            if d in unavailable[p]:
                continue
            if counts[p] >= max_shifts[p]:
                continue
            if last != -1:
                if p == last:
                    continue
                if (last, p) in forbidden:
                    continue
            # feasibility pruning: remaining days
            remaining = days - d - 1  # after this assignment? total remaining days including? 
            # quick check min
            new_counts = list(counts)
            new_counts[p] += 1
            # ensure future possible: for each i, new_counts[i] + remaining_possible >= min
            # simple: remaining days after choosing this = days-d-1
            rem_after = days - d - 1
            ok = True
            for i in range(n):
                # max possible additional
                max_add = max_shifts[i] - new_counts[i]
                if max_add < 0:
                    ok = False; break
                # min needed
                min_needed = min_shifts[i] - new_counts[i]
                if min_needed > rem_after:
                    ok = False; break
                # also can't exceed? 
            if not ok:
                continue
            # also if one person can't fill due to consecutiveness? skip
            res = dp(d + 1, p, tuple(new_counts))
            if res is None:
                continue
            cand_cost = cost[p][d] + res[0]
            cand_spread = res[1]
            cand = (cand_cost, cand_spread)
            if best is None or cand < best:
                best = cand
        return best

    # initial counts tuple
    init_counts = tuple([0] * n)
    if dp(0, -1, init_counts) is None:
        return None

    # reconstruct
    result = [None] * days
    d = 0
    last = -1
    counts = list(init_counts)
    while d < days:
        # choose p minimizing
        best_choice = None
        for p in range(n):
            if d in unavailable[p]:
                continue
            if counts[p] >= max_shifts[p]:
                continue
            if last != -1:
                if p == last:
                    continue
                if (last, p) in forbidden:
                    continue
            new_counts = list(counts)
            new_counts[p] += 1
            rem_after = days - d - 1
            ok = True
            for i in range(n):
                if new_counts[i] > max_shifts[i]:
                    ok = False; break
                if min_shifts[i] - new_counts[i] > rem_after:
                    ok = False; break
            if not ok:
                continue
            res = dp(d + 1, p, tuple(new_counts))
            if res is None:
                continue
            cand = (cost[p][d] + res[0], res[1])
            if best_choice is None or cand < best_choice[0]:
                best_choice = (cand, p, new_counts)
        if best_choice is None:
            return None
        _, p, new_counts = best_choice
        result[d] = names[p]
        counts = new_counts
        last = p
        d += 1
    return result


if __name__ == "__main__":
    if len(sys.argv) >= 2:
        with open(sys.argv[1], encoding="utf-8") as f:
            problem = json.load(f)
        print(json.dumps(solve(problem), ensure_ascii=False))