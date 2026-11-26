"""Optimal duty roster via dynamic programming over (shift counts, last person)."""
import json
import sys

_BITS = 5  # counts per person fit into 5 bits (days <= 21 < 32)
_MASK = (1 << _BITS) - 1


def solve(problem: dict):
    days = int(problem.get("days", 0))
    people = problem.get("people") or []
    n = len(people)
    if days <= 0:
        return []
    if n == 0:
        return None
    default_cost = int(problem.get("default_cost", 1) if problem.get("default_cost") is not None else 1)

    names = [p["name"] for p in people]
    index = {name: i for i, name in enumerate(names)}
    max_consec = (days + 1) // 2  # nobody works two days in a row

    caps, mins, costs = [], [], []
    for p in people:
        mx = int(p["max_shifts"])
        mn = int(p.get("min_shifts") or 0)
        cap = max(0, min(mx, days, max_consec))
        if mn > cap:
            return None
        caps.append(cap)
        mins.append(max(mn, 0))
        unavailable = {int(d) for d in (p.get("unavailable") or [])}
        pc = {int(k): int(v) for k, v in (p.get("cost") or {}).items()}
        costs.append([None if d in unavailable else pc.get(d, default_cost) for d in range(days)])
    if sum(mins) > days:
        return None

    # forbid[a][b]: b cannot work the day right after a
    forbid = [[a == b for b in range(n)] for a in range(n + 1)]
    forbid[n] = [False] * n  # "nobody" before day 0
    for pair in problem.get("forbidden_pairs") or []:
        if len(pair) != 2:
            continue
        a, b = index.get(pair[0]), index.get(pair[1])
        if a is None or b is None:
            continue
        forbid[a][b] = forbid[b][a] = True

    shifts = [_BITS * i for i in range(n)]
    incs = [1 << s for s in shifts]

    def deficit(code):
        d = 0
        for i in range(n):
            c = (code >> shifts[i]) & _MASK
            if c < mins[i]:
                d += mins[i] - c
        return d

    # state key = code << 3 | last   (last == n means nobody yet)
    cur = {n: 0}
    parents = []
    for d in range(days):
        remaining_after = days - d - 1
        day_costs = [costs[i][d] for i in range(n)]
        nxt = {}
        par = {}
        for key, c in cur.items():
            last = key & 7
            code = key >> 3
            base_def = deficit(code)
            fl = forbid[last]
            for i in range(n):
                dc = day_costs[i]
                if dc is None or fl[i]:
                    continue
                cnt = (code >> shifts[i]) & _MASK
                if cnt >= caps[i]:
                    continue
                ndef = base_def - 1 if cnt < mins[i] else base_def
                if ndef > remaining_after:
                    continue
                nkey = ((code + incs[i]) << 3) | i
                nc = c + dc
                old = nxt.get(nkey)
                if old is None or nc < old:
                    nxt[nkey] = nc
                    par[nkey] = key
        if not nxt:
            return None
        parents.append(par)
        cur = nxt

    best_key = None
    best_score = None
    for key, c in cur.items():
        code = key >> 3
        counts = [(code >> shifts[i]) & _MASK for i in range(n)]
        score = (c, max(counts) - min(counts))
        if best_score is None or score < best_score:
            best_score = score
            best_key = key
    if best_key is None:
        return None

    result = []
    key = best_key
    for d in range(days - 1, -1, -1):
        result.append(names[key & 7])
        key = parents[d][key]
    result.reverse()
    return result


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("usage: python3 roster.py problem.json", file=sys.stderr)
        return 2
    with open(argv[0], encoding="utf-8") as f:
        problem = json.load(f)
    print(json.dumps(solve(problem), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
