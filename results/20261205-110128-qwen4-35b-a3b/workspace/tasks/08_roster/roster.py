#!/usr/bin/env python3
"""Optimal duty roster (task 08).

solve(problem: dict) -> list[str] | None

DP over days. State = (last person index, tuple of shifts per person so far).
Among all feasible schedules the objective is lexicographic:
    1) minimal total cost, then
    2) minimal spread = max(counts) - min(counts) over ALL people.
The DP minimizes a combined key: each completed schedule's (cost, spread) is
compared exactly because spread only changes at the end; to make per-state
pruning sound we keep for every state the best pair (cost_so_far) AND carry
counts in the state itself, so the final spread is computable from the state.
State space stays small thanks to: nobody two days in a row (max shifts <= 11),
per-day bounds and dominance by cost at identical (last, counts).
"""

from __future__ import annotations

import json
import sys


def solve(problem: dict):
    days = problem["days"]
    people = problem["people"]
    n = len(people)
    names = [p["name"] for p in people]

    max_sh = [int(p["max_shifts"]) for p in people]
    min_sh = [int(p.get("min_shifts", 0)) for p in people]
    default_cost = int(problem.get("default_cost", 1))

    forb = set()
    for a, b in (problem.get("forbidden_pairs") or []):
        if a == b:
            continue
        ia, ib = names.index(a), names.index(b)
        forb.add((ia, ib))
        forb.add((ib, ia))

    cost = [[0] * days for _ in range(n)]
    allowed = [[True] * days for _ in range(n)]
    for i, p in enumerate(people):
        cmap = {int(k): int(v) for k, v in (p.get("cost") or {}).items()}
        unav = set(int(d) for d in (p.get("unavailable") or []))
        for d in range(days):
            cost[i][d] = cmap.get(d, default_cost)
            allowed[i][d] = d not in unav

    # --- global feasibility quick checks -----------------------------------
    if sum(max_sh) < days:
        return None
    if any(min_sh[i] > max_sh[i] for i in range(n)):
        return None
    if sum(min_sh) > sum(max_sh):
        return None
    # min shifts also bounded by days available respecting no-consecutive rule:
    for i in range(n):
        avail_days = [d for d in range(days) if allowed[i][d]]
        cap_alone = (len(avail_days) + 1) // 2  # max non-adjacent picks overall
        if min_sh[i] > len(avail_days) or min_sh[i] > days:
            return None

    INF = float("inf")

    # --- forward DP ----------------------------------------------------------
    # layers[d][state] = (cost_so_far, parent_state_or_None_at_prev_layer_index)
    states0 = {}
    for i in range(n):
        if not allowed[i][0]:
            continue
        counts = [0] * n
        counts[i] = 1
        if counts[i] > max_sh[i]:
            continue
        states0[(i, tuple(counts))] = cost[i][0]

    layer_states = [states0]           # states alive AFTER assigning day d
    layer_parents = []                 # per transition: dict state->prev_state

    cur = states0
    for d in range(1, days):
        nxt = {}
        par = {}
        for (last, counts), c in cur.items():
            cl = list(counts)
            for i in range(n):
                if not allowed[i][d] or i == last:
                    continue
                if (i, last) in forb:
                    continue
                newc = list(cl)
                newc[i] += 1
                if newc[i] > max_sh[i]:
                    continue
                ns = (tuple(newc), ) 
                key = (i, tuple(newc))
                val = c + cost[i][d]
                old = nxt.get(key)
                # same state: keep cheaper partial cost (future identical)
                if old is None or val < old[0]:
                    nxt[key] = (val, (last, counts))
        cur = {k: v[0] for k, v in nxt.items()}
        layer_parents.append({k: v[1] for k, v in nxt.items()})
        if not cur:
            return None
        # prune states that can no longer satisfy everyone's min_shifts? safe because
        # future must raise counts[i] to >= min_sh[i]; remaining days give at most
        # ceil(remaining/2) picks for a person due to the no-consecutive rule.
        rem = days - 1 - d
        pruned = {}
        for key, c in cur.items():
            i_last, counts = key[0], key[1]
            ok = True
            for j in range(n):
                deficit = min_sh[j] - counts[j]
                if deficit <= 0:
                    continue
                # person j can work at most ceil(rem/2)+? days among the remaining
                cap_j = (rem + 1) // 2 + (1 if d % 2 == 0 and j != i_last else 0) * 0
                # conservative bound: each future day adds at most one shift, but
                # no two in a row for the SAME person -> max extra picks <= ceil(rem/2)?
                # not exactly true if they already worked recently; use safe cap:
                cap_j = rem - (1 if False else 0)
                if deficit > min(cap_j, rem):
                    ok = False
                    break
            if ok:
                pruned[key] = c
        cur = pruned

    # --- pick best final state lexicographically by (cost, spread) -----------
    best_key = None
    best_val = None
    for key, c in cur.items():
        counts = list(key[1])
        spread = max(counts) - min(counts) if n else 0
        # check everyone's min reached here (counts final now)
        if any(counts[j] < min_sh[j] or counts[j] > max_sh[j] for j in range(n)):
            continue
        val = (c, spread)
        if best_val is None or val < best_val:
            best_val = val
            best_key = key

    if best_key is None:
        return None

    # --- reconstruct ---------------------------------------------------------
    result = [None] * days
    state = best_key
    for d in range(days - 1, -1, -1):
        person = state[0]
        result[d] = names[person]
        if d > 0:
            state = layer_parents[d - 1][state]

    return result


def main(argv):
    if len(argv) < 2:
        print("usage: python3 roster.py problem.json", file=sys.stderr)
        return 1
    with open(argv[1], encoding="utf-8") as f:
        problem = json.load(f)
    result = solve(problem)
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))