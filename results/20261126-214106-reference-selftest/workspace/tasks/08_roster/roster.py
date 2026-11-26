import json
import sys


def solve(problem):
    days = problem["days"]
    people = problem["people"]
    n = len(people)
    names = [p["name"] for p in people]
    idx = {nm: i for i, nm in enumerate(names)}
    dc = problem.get("default_cost", 1)
    mx = [p["max_shifts"] for p in people]
    mn = [p.get("min_shifts", 0) for p in people]
    unav = [set(p.get("unavailable", [])) for p in people]
    cost = [[(p.get("cost") or {}).get(str(d), dc) for d in range(days)] for p in people]
    bad = [[False] * n for _ in range(n)]
    for a, b in problem.get("forbidden_pairs", []):
        if a in idx and b in idx:
            bad[idx[a]][idx[b]] = bad[idx[b]][idx[a]] = True
    for i in range(n):
        bad[i][i] = True
    if sum(mn) > days:
        return None

    B = days + 1
    pw = [B ** i for i in range(n)]

    def feasible(counts, rem):
        need = sum(max(0, mn[i] - counts[i]) for i in range(n))
        room = sum(mx[i] - counts[i] for i in range(n))
        return need <= rem <= room

    # layer: key=(last, code) -> (cost, prev_key, counts)
    layer = {(-1, 0): (0, None, (0,) * n)}
    layers = []
    for d in range(days):
        rem_after = days - d - 1
        nxt = {}
        for key, (c, _, counts) in layer.items():
            last = key[0]
            code = key[1]
            for i in range(n):
                if last >= 0 and bad[last][i]:
                    continue
                if d in unav[i] or counts[i] >= mx[i]:
                    continue
                nc = counts[:i] + (counts[i] + 1,) + counts[i + 1:]
                if not feasible(nc, rem_after):
                    continue
                nk = (i, code + pw[i])
                v = c + cost[i][d]
                old = nxt.get(nk)
                if old is None or v < old[0]:
                    nxt[nk] = (v, key, nc)
        layers.append(nxt)
        layer = nxt
        if not layer:
            return None
    best = None
    for key, (c, _, counts) in layer.items():
        if any(counts[i] < mn[i] for i in range(n)):
            continue
        score = (c, max(counts) - min(counts))
        if best is None or score < best[0]:
            best = (score, key)
    if best is None:
        return None
    key = best[1]
    out = []
    for d in range(days - 1, -1, -1):
        out.append(names[key[0]])
        key = layers[d][key][1]
    return out[::-1]


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        print(json.dumps(solve(json.load(f)), ensure_ascii=False))
