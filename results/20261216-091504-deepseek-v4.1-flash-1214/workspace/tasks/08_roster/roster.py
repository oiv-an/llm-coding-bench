import json
import sys


def solve(problem: dict):
    days = int(problem["days"])
    people = problem.get("people") or []
    n = len(people)
    if n == 0:
        return None
    default_cost = int(problem.get("default_cost", 1))

    names = [p["name"] for p in people]
    max_shifts = [int(p["max_shifts"]) for p in people]
    min_shifts = [int(p.get("min_shifts", 0)) for p in people]
    unavailable = [set(int(d) for d in (p.get("unavailable") or [])) for p in people]
    costs = []
    for p in people:
        raw = p.get("cost") or {}
        row = [default_cost] * days
        for k, v in raw.items():
            try:
                d = int(k)
            except (TypeError, ValueError):
                continue
            if 0 <= d < days:
                row[d] = int(v)
        costs.append(row)

    index = {name: i for i, name in enumerate(names)}
    forbidden = [[False] * n for _ in range(n)]
    for pair in problem.get("forbidden_pairs") or []:
        if len(pair) != 2:
            continue
        a = index.get(pair[0])
        b = index.get(pair[1])
        if a is not None and b is not None:
            forbidden[a][b] = True
            forbidden[b][a] = True

    if days == 0:
        return []
    if sum(max_shifts) < days:
        return None
    for i in range(n):
        if min_shifts[i] > max_shifts[i] or min_shifts[i] > days:
            return None

    base = max(max_shifts) + 1
    if base < days + 1:
        base = days + 1
    powers = [1] * n
    for i in range(1, n):
        powers[i] = powers[i - 1] * base

    def get_count(code, p):
        return (code // powers[p]) % base

    # Precompute available people per day.
    avail = []
    for d in range(days):
        avail.append([p for p in range(n) if d not in unavailable[p]])

    # state key = code * n + last ; last = -1 initially encoded separately.
    # Start before day 0 with all counts zero and no last person.
    layer = {0: 0}  # key 0 special with last sentinel handled below
    # Represent first day separately.
    parent_layers = []

    first = {}
    first_parent = {}
    d = 0
    for p in avail[0]:
        if max_shifts[p] < 1:
            continue
        code = powers[p]
        key = code * n + p
        c = costs[p][0]
        old = first.get(key)
        if old is None or c < old:
            first[key] = c
            first_parent[key] = None
    layer = first
    parent_layers.append(first_parent)
    if not layer:
        return None

    # prune day 0
    def prune(layer_dict, day):
        remaining = days - (day + 1)
        out = {}
        for key, cost in layer_dict.items():
            code = key // n
            ok = True
            cap = 0
            for p in range(n):
                cnt = (code // powers[p]) % base
                if cnt + remaining < min_shifts[p]:
                    ok = False
                    break
                cap += max_shifts[p] - cnt
            if ok and cap >= remaining:
                out[key] = cost
        return out

    layer = prune(layer, 0)
    if not layer:
        return None

    for d in range(1, days):
        new_layer = {}
        new_parent = {}
        day_avail = avail[d]
        day_costs = [costs[p][d] for p in range(n)]
        for key, cost in layer.items():
            last = key % n
            code = key // n
            for p in day_avail:
                if p == last or forbidden[last][p]:
                    continue
                cnt = (code // powers[p]) % base
                if cnt >= max_shifts[p]:
                    continue
                ncode = code + powers[p]
                nkey = ncode * n + p
                ncost = cost + day_costs[p]
                old = new_layer.get(nkey)
                if old is None or ncost < old:
                    new_layer[nkey] = ncost
                    new_parent[nkey] = key
        if not new_layer:
            return None
        new_layer = prune(new_layer, d)
        if not new_layer:
            return None
        parent_layers.append(new_parent)
        layer = new_layer

    # Choose best final state: min cost, then min range of shift counts.
    best_key = None
    best_cost = None
    best_range = None
    for key, cost in layer.items():
        code = key // n
        counts = [(code // powers[p]) % base for p in range(n)]
        if any(counts[p] < min_shifts[p] for p in range(n)):
            continue
        rng = max(counts) - min(counts)
        if (best_cost is None or cost < best_cost or
                (cost == best_cost and rng < best_range)):
            best_cost = cost
            best_range = rng
            best_key = key
    if best_key is None:
        return None

    schedule = [None] * days
    key = best_key
    for d in range(days - 1, -1, -1):
        p = key % n
        schedule[d] = names[p]
        if d > 0:
            key = parent_layers[d][key]
    return schedule


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python3 roster.py problem.json", file=sys.stderr)
        sys.exit(1)
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        problem_data = json.load(f)
    print(json.dumps(solve(problem_data), ensure_ascii=False))
