"""Task 08: optimal duty roster (stdlib only).

Exact two-phase search:
  1. DP over (day, previous person, shift counts) -> minimal total cost.
  2. Among min-cost schedules, DFS with the DP table as an exact admissible
     heuristic -> minimal (max shifts - min shifts) spread.
Counts per person <= 11 (no two consecutive days, 21 days), so the count
vector is packed in base 12 into a single int key.
"""

import json
import sys


def solve(problem: dict):
    days = problem["days"]
    people = problem["people"]
    n = len(people)
    names = [p["name"] for p in people]
    default_cost = problem.get("default_cost", 1)
    maxs = [p["max_shifts"] for p in people]
    mins = [p.get("min_shifts", 0) for p in people]
    unavail = [set(p.get("unavailable", [])) for p in people]

    # cost[day][person]
    cost = []
    for d in range(days):
        row = []
        for p in people:
            row.append(p.get("cost", {}).get(str(d), default_cost))
        cost.append(row)

    # forbidden adjacency (includes self: nobody works two days in a row)
    forbidden = [[False] * n for _ in range(n)]
    for i in range(n):
        forbidden[i][i] = True
    idx = {name: i for i, name in enumerate(names)}
    for a, b in problem.get("forbidden_pairs", []):
        ia, ib = idx[a], idx[b]
        forbidden[ia][ib] = True
        forbidden[ib][ia] = True

    allowed = [[i for i in range(n) if d not in unavail[i]] for d in range(days)]
    if any(not a for a in allowed):
        return None
    if sum(maxs) < days or any(mins[i] > maxs[i] for i in range(n)):
        return None

    BASE = 12
    powers = [BASE ** i for i in range(n)]

    def counts_vec(counts):
        v = 0
        for i in range(n):
            v += counts[i] * powers[i]
        return v

    # ---- Phase 1: minimal cost DP, layer per day ----
    # states: {(prev, packed_counts): cost}; prev == n means "no previous"
    states = {(n, 0): 0}
    layers = [states]
    for d in range(days):
        nxt = {}
        for (prev, vec), c in states.items():
            for i in allowed[d]:
                if prev != n and forbidden[prev][i]:
                    continue
                cnt_i = (vec // powers[i]) % BASE
                if cnt_i >= maxs[i]:
                    continue
                key = (i, vec + powers[i])
                nc = c + cost[d][i]
                old = nxt.get(key)
                if old is None or nc < old:
                    nxt[key] = nc
        if not nxt:
            return None
        states = nxt
        layers.append(states)

    # final states must satisfy min_shifts
    best_cost = None
    for (prev, vec), c in states.items():
        ok = True
        for i in range(n):
            if (vec // powers[i]) % BASE < mins[i]:
                ok = False
                break
        if ok and (best_cost is None or c < best_cost):
            best_cost = c
    if best_cost is None:
        return None

    # suffix heuristic: h[d][prev][vec] = min remaining cost for days d..end
    # (without min_shifts constraints -> admissible lower bound)
    h = [None] * (days + 1)
    h[days] = {}
    for (prev, vec), c in states.items():
        h[days][(prev, vec)] = 0
    # rebuild forward layers already stored; compute h backwards using
    # transitions: h[d](prev,vec) = min over i of cost[d][i] + h[d+1](i,vec+e_i)
    # We need h keyed by (prev, vec) reachable at start of day d; compute from
    # layers[d] keys directly.
    for d in range(days - 1, -1, -1):
        hd = {}
        hnext = h[d + 1]
        for (prev, vec) in layers[d]:
            best = None
            for i in allowed[d]:
                if prev != n and forbidden[prev][i]:
                    continue
                cnt_i = (vec // powers[i]) % BASE
                if cnt_i >= maxs[i]:
                    continue
                rest = hnext.get((i, vec + powers[i]))
                if rest is None:
                    continue
                val = cost[d][i] + rest
                if best is None or val < best:
                    best = val
            if best is not None:
                hd[(prev, vec)] = best
        h[d] = hd

    # ---- Phase 2: minimal spread among min-cost schedules ----
    # Try spreads ascending; DFS pruned by exact remaining-cost heuristic.
    base_shifts = days // n
    for spread in range(0, days + 1):
        lo = max(0, base_shifts - spread)
        hi = base_shifts + spread
        # counts must lie in [lo, hi] intersected with [mins, maxs];
        # a valid distribution needs sum(lo_i) <= days <= sum(hi_i)
        lows = [max(lo, mins[i]) for i in range(n)]
        highs = [min(hi, maxs[i]) for i in range(n)]
        if any(lows[i] > highs[i] for i in range(n)):
            continue
        if sum(lows) > days or sum(highs) < days:
            continue

        path = []
        found = None

        def dfs(d, prev, vec, spent, counts):
            nonlocal found
            if found is not None:
                return
            if d == days:
                for i in range(n):
                    if counts[i] < lows[i]:
                        return
                found = list(path)
                return
            rem = h[d].get((prev, vec))
            if rem is None or spent + rem > best_cost:
                return
            # capacity check: remaining days must fit into remaining hi slots
            left = days - d
            capacity = 0
            for i in range(n):
                capacity += highs[i] - counts[i]
            if capacity < left:
                return
            for i in allowed[d]:
                if prev != n and forbidden[prev][i]:
                    continue
                if counts[i] >= highs[i]:
                    continue
                nspent = spent + cost[d][i]
                nvec = vec + powers[i]
                rest = h[d + 1].get((i, nvec))
                if rest is None or nspent + rest > best_cost:
                    continue
                counts[i] += 1
                path.append(i)
                dfs(d + 1, i, nvec, nspent, counts)
                path.pop()
                counts[i] -= 1
                if found is not None:
                    return

        dfs(0, n, 0, 0, [0] * n)
        if found is not None:
            return [names[i] for i in found]

    return None


if __name__ == "__main__":
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        problem = json.load(f)
    print(json.dumps(solve(problem), ensure_ascii=False))
