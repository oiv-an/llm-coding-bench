from __future__ import annotations

import json
import sys
from typing import Any

_INF = 10**18
_BITS = 5
_MASK = (1 << _BITS) - 1


def solve(problem: dict[str, Any]) -> list[str] | None:
    days: int = int(problem["days"])
    people_raw: list[dict[str, Any]] = problem["people"]
    n_people = len(people_raw)

    if days == 0:
        return []
    if n_people == 0:
        return None
    if n_people == 1 and days > 1:
        return None

    default_cost = int(problem.get("default_cost", 1))
    names = [p["name"] for p in people_raw]
    name_to_idx = {name: i for i, name in enumerate(names)}

    min_shifts = [int(p.get("min_shifts", 0)) for p in people_raw]
    max_shifts = [int(p["max_shifts"]) for p in people_raw]

    avail = [[True] * days for _ in range(n_people)]
    costs = [[default_cost] * days for _ in range(n_people)]

    for i, p in enumerate(people_raw):
        for d in p.get("unavailable", ()):
            if 0 <= d < days:
                avail[i][d] = False
        for d_str, val in p.get("cost", {}).items():
            d = int(d_str)
            if 0 <= d < days:
                costs[i][d] = int(val)

    # Precompute exact max non-consecutive available shifts for person i in [start .. days-1]
    # max_indep[i][start] for start in 0..days+1
    max_indep = [[0] * (days + 2) for _ in range(n_people)]
    for i in range(n_people):
        row = max_indep[i]
        av = avail[i]
        for d in range(days - 1, -1, -1):
            take = (1 + row[d + 2]) if av[d] else 0
            skip = row[d + 1]
            row[d] = take if take > skip else skip

    eff_max = [min(max_shifts[i], max_indep[i][0]) for i in range(n_people)]
    for i in range(n_people):
        if min_shifts[i] < 0 or max_shifts[i] < 0 or min_shifts[i] > eff_max[i]:
            return None
    if sum(min_shifts) > days or sum(eff_max) < days:
        return None

    # Forbidden adjacency matrix (symmetric, including self)
    allowed_adj = [[True] * n_people for _ in range(n_people)]
    for i in range(n_people):
        allowed_adj[i][i] = False
    for pair in problem.get("forbidden_pairs", ()):
        if len(pair) == 2 and pair[0] in name_to_idx and pair[1] in name_to_idx:
            u = name_to_idx[pair[0]]
            v = name_to_idx[pair[1]]
            allowed_adj[u][v] = False
            allowed_adj[v][u] = False

    # Allowed next people for each (day, prev)
    allowed_next: list[list[list[int]]] = [
        [
            [nxt for nxt in range(n_people) if avail[nxt][d] and allowed_adj[prev][nxt]]
            for prev in range(n_people)
        ]
        for d in range(days)
    ]
    day0_candidates = [p for p in range(n_people) if avail[p][0] and eff_max[p] > 0]
    if not day0_candidates:
        return None

    # Exact relaxed backward DP lower bound h_back[d][prev]:
    # minimum cost to assign days d..days-1 given day d-1 was assigned to prev
    # (respecting avail & allowed_adj, ignoring shift count bounds).
    h_back = [[0] * n_people for _ in range(days + 1)]
    for d in range(days - 1, 0, -1):
        nxt_row = h_back[d + 1]
        cur_row = h_back[d]
        for prev in range(n_people):
            best = _INF
            for nxt in allowed_next[d][prev]:
                v = costs[nxt][d] + nxt_row[nxt]
                if v < best:
                    best = v
            cur_row[prev] = best

    # Precompute for each (d, last, person): max additional shifts person can take in d+1..days-1
    # Note: if person is forbidden on day d+1 (not allowed_adj[last][person]), earliest is d+2.
    max_add_table: list[list[list[int]]] = [
        [
            [
                max_indep[p][d + 1] if allowed_adj[last][p] else max_indep[p][d + 2]
                for p in range(n_people)
            ]
            for last in range(n_people)
        ]
        for d in range(days)
    ]

    shifts_bits = [i * _BITS for i in range(n_people)]
    inc_bits = [1 << (i * _BITS) for i in range(n_people)]
    ceil_avg = (days + n_people - 1) // n_people
    floor_avg = days // n_people
    max_min_shift = max(min_shifts)

    def check_state_and_lb_spread(
        d: int, last: int, key: int
    ) -> int:
        """Return admissible lower bound on final spread, or -1 if infeasible."""
        rem = days - 1 - d
        needed_sum = 0
        cap_sum = 0
        cur_max = ceil_avg if ceil_avg > max_min_shift else max_min_shift
        max_possible_min = floor_avg
        m_add = max_add_table[d][last]

        for p in range(n_people):
            c = (key >> shifts_bits[p]) & _MASK
            add = m_add[p]
            ub_p = c + add
            if ub_p > eff_max[p]:
                ub_p = eff_max[p]
            if ub_p < min_shifts[p]:
                return -1
            if c < min_shifts[p]:
                needed_sum += min_shifts[p] - c
            cap_sum += ub_p - c
            if c > cur_max:
                cur_max = c
            if ub_p < max_possible_min:
                max_possible_min = ub_p

        if needed_sum > rem or cap_sum < rem:
            return -1
        return cur_max - max_possible_min

    def calc_spread(key: int) -> int:
        mn = days
        mx = 0
        for p in range(n_people):
            c = (key >> shifts_bits[p]) & _MASK
            if c < mn:
                mn = c
            if c > mx:
                mx = c
        return mx - mn

    # Phase 1: Fast Beam Search to get a tight feasible upper bound (ub_cost, ub_spread, best_path)
    best_cost = _INF
    best_spread = _INF
    best_schedule: list[int] | None = None

    BEAM_WIDTH = 400
    beam: list[tuple[int, int, int, int, int, list[int]]] = []
    # tuple: (f_cost, lb_spread, g_cost, last, key, path)
    for p in day0_candidates:
        hb = h_back[1][p]
        if hb >= _INF:
            continue
        key = inc_bits[p]
        lb_sp = check_state_and_lb_spread(0, p, key)
        if lb_sp < 0:
            continue
        g = costs[p][0]
        beam.append((g + hb, lb_sp, g, p, key, [p]))

    for d in range(1, days):
        if not beam:
            break
        seen_beam: dict[tuple[int, int], tuple[int, int, int, int, int, list[int]]] = {}
        hb_next = h_back[d + 1]
        for _, _, g, prev, key, path in beam:
            for nxt in allowed_next[d][prev]:
                c_nxt = (key >> shifts_bits[nxt]) & _MASK
                if c_nxt >= eff_max[nxt]:
                    continue
                hb = hb_next[nxt]
                if hb >= _INF:
                    continue
                nkey = key + inc_bits[nxt]
                ng = g + costs[nxt][d]
                state_id = (nxt, nkey)
                existing = seen_beam.get(state_id)
                if existing is not None and existing[2] <= ng:
                    continue
                lb_sp = check_state_and_lb_spread(d, nxt, nkey)
                if lb_sp < 0:
                    continue
                seen_beam[state_id] = (ng + hb, lb_sp, ng, nxt, nkey, path + [nxt])
        if len(seen_beam) > BEAM_WIDTH:
            beam = sorted(seen_beam.values(), key=lambda x: (x[0], x[1], x[2]))[:BEAM_WIDTH]
        else:
            beam = list(seen_beam.values())

    for _, _, g, _, key, path in beam:
        sp = calc_spread(key)
        if g < best_cost or (g == best_cost and sp < best_spread):
            best_cost = g
            best_spread = sp
            best_schedule = path

    # Early exit: if beam already reached global theoretical lower bound on BOTH cost and spread!
    # Check min possible day-0 cost + h_back[1][p]
    global_lb_cost = min(
        (costs[p][0] + h_back[1][p] for p in day0_candidates if h_back[1][p] < _INF),
        default=_INF,
    )
    if global_lb_cost >= _INF:
        return None
    global_lb_spread = max(ceil_avg, max_min_shift) - min(floor_avg, min(eff_max))
    if best_schedule is not None and best_cost == global_lb_cost and best_spread == global_lb_spread:
        return [names[p] for p in best_schedule]

    # Phase 2: Exact Pruned Layered DP (guarantees global optimum!)
    # Prunes any state that CANNOT strictly improve upon (best_cost, best_spread).
    dp_cost: list[dict[int, int]] = [{} for _ in range(n_people)]
    parents: list[list[dict[int, int]]] = [
        [{} for _ in range(n_people)] for _ in range(days)
    ]

    for p in day0_candidates:
        hb = h_back[1][p]
        if hb >= _INF:
            continue
        g = costs[p][0]
        f = g + hb
        if f > best_cost:
            continue
        key = inc_bits[p]
        lb_sp = check_state_and_lb_spread(0, p, key)
        if lb_sp < 0:
            continue
        if f == best_cost and lb_sp >= best_spread:
            continue
        dp_cost[p][key] = g
        parents[0][p][key] = -1

    for d in range(1, days):
        next_dp: list[dict[int, int]] = [{} for _ in range(n_people)]
        cur_parents = parents[d]
        hb_next = h_back[d + 1]
        adj_d = allowed_next[d]

        for prev in range(n_people):
            prev_map = dp_cost[prev]
            if not prev_map:
                continue
            candidates = adj_d[prev]
            if not candidates:
                continue

            for nxt in candidates:
                hb = hb_next[nxt]
                if hb >= _INF:
                    continue
                step_cost = costs[nxt][d]
                max_c = eff_max[nxt]
                sh_nxt = shifts_bits[nxt]
                inc_nxt = inc_bits[nxt]
                nxt_map = next_dp[nxt]
                nxt_par = cur_parents[nxt]
                cost_limit = best_cost - hb

                for key, g in prev_map.items():
                    if ((key >> sh_nxt) & _MASK) >= max_c:
                        continue
                    ng = g + step_cost
                    if ng > cost_limit:
                        continue
                    nkey = key + inc_nxt
                    old = nxt_map.get(nkey)
                    if old is not None and old <= ng:
                        continue
                    if old is None:
                        lb_sp = check_state_and_lb_spread(d, nxt, nkey)
                        if lb_sp < 0:
                            continue
                        if ng == cost_limit and lb_sp >= best_spread:
                            continue
                    nxt_map[nkey] = ng
                    nxt_par[nkey] = prev

        dp_cost = next_dp
        if not any(dp_cost):
            break

    # Check if exact DP found an improvement over best_schedule
    dp_best_last = -1
    dp_best_key = -1
    for last in range(n_people):
        for key, g in dp_cost[last].items():
            sp = calc_spread(key)
            if g < best_cost or (g == best_cost and sp < best_spread):
                best_cost = g
                best_spread = sp
                dp_best_last = last
                dp_best_key = key

    if dp_best_last != -1:
        sched = [0] * days
        cur_last = dp_best_last
        cur_key = dp_best_key
        for d in range(days - 1, -1, -1):
            sched[d] = cur_last
            prev_last = parents[d][cur_last][cur_key]
            cur_key -= inc_bits[cur_last]
            cur_last = prev_last
        best_schedule = sched

    if best_schedule is None:
        return None
    return [names[p] for p in best_schedule]


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Usage: python3 roster.py problem.json", file=sys.stderr)
        return 1
    with open(argv[1], "r", encoding="utf-8") as f:
        problem = json.load(f)
    result = solve(problem)
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
