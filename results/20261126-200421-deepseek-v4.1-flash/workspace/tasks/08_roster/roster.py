import json
import sys


def solve(problem):
    days = problem["days"]
    people = problem["people"]
    P = len(people)
    default_cost = problem.get("default_cost", 1)
    forbidden = set()
    for a, b in problem.get("forbidden_pairs", []):
        # convert names to indices
        pass
    name_idx = {p["name"]: i for i, p in enumerate(people)}
    for a, b in problem.get("forbidden_pairs", []):
        i, j = name_idx[a], name_idx[b]
        forbidden.add((i, j))
        forbidden.add((j, i))

    max_shifts = [p["max_shifts"] for p in people]
    min_shifts = [p.get("min_shifts", 0) for p in people]
    unavailable = [set(p.get("unavailable", [])) for p in people]

    def cost_of(i, d):
        c = people[i].get("cost", {}).get(str(d))
        if c is None:
            return default_cost
        return c

    # DP layers
    # layer: dict key (last, counts_tuple) -> (cost, prev_key, person)
    # day 0
    layers = []
    layer0 = {}
    for p in range(P):
        if 0 in unavailable[p]:
            continue
        if max_shifts[p] < 1:
            continue
        counts = [0] * P
        counts[p] = 1
        key = (p, tuple(counts))
        layer0[key] = (cost_of(p, 0), None, p)
    layers.append(layer0)

    for d in range(1, days):
        prev_layer = layers[-1]
        cur = {}
        for key, (csofar, prev_key, last_p) in prev_layer.items():
            counts = list(key[1])
            for p in range(P):
                if d in unavailable[p]:
                    continue
                if p == last_p:
                    continue
                if (last_p, p) in forbidden:
                    continue
                if counts[p] + 1 > max_shifts[p]:
                    continue
                new_counts = counts[:]
                new_counts[p] += 1
                nk = (p, tuple(new_counts))
                nc = csofar + cost_of(p, d)
                if nk not in cur or nc < cur[nk][0]:
                    cur[nk] = (nc, key, p)
        layers.append(cur)
        if not cur:
            break

    if days == 0:
        return []

    final_layer = layers[-1] if layers else {}
    # filter feasible by min_shifts
    candidates = []
    for key, (cost, prev, last) in final_layer.items():
        counts = key[1]
        ok = True
        for i in range(P):
            if counts[i] < min_shifts[i] or counts[i] > max_shifts[i]:
                ok = False
                break
        if ok:
            diff = max(counts) - min(counts)
            candidates.append((cost, diff, key))

    if not candidates:
        return None

    # choose min cost, then min diff
    best = min(candidates, key=lambda x: (x[0], x[1]))
    best_key = best[2]

    # backtrack
    assignment = [None] * days
    key = best_key
    for d in range(days - 1, -1, -1):
        info = layers[d][key]
        assignment[d] = info[2]
        key = info[1]
        if key is None:
            break

    names = [people[i]["name"] for i in assignment]
    return names


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        problem = json.load(f)
    result = solve(problem)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
