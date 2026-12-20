import json
import sys

sys.setrecursionlimit(10000)


def solve(problem):
    days = int(problem["days"])
    people = problem["people"]
    n = len(people)

    name_idx = {p["name"]: i for i, p in enumerate(people)}
    forbidden = set()
    for pair in problem.get("forbidden_pairs", []):
        a = name_idx[pair[0]]
        b = name_idx[pair[1]]
        forbidden.add((a, b))
        forbidden.add((b, a))

    max_shift = [int(p["max_shifts"]) for p in people]
    min_shift = [int(p.get("min_shifts", 0)) for p in people]
    unavailable = [set(int(d) for d in p.get("unavailable", [])) for p in people]

    default_cost = int(problem.get("default_cost", 1))
    costs = []
    for i, p in enumerate(people):
        row = []
        for d in range(days):
            row.append(int(p["cost"][str(d)]) if str(d) in p.get("cost", {}) else default_cost)
        costs.append(row)

    total_max = sum(max_shift)
    if days > total_max:
        return None
    if days < sum(min_shift):
        return None

    counts = [0] * n
    assign = [0] * days

    best_cost = {"v": None}
    best_assign = {"v": None}

    def dfs(d, last, cur_cost):
        if best_cost["v"] is not None and cur_cost >= best_cost["v"]:
            return
        if d == days:
            if all(min_shift[i] <= counts[i] <= max_shift[i] for i in range(n)):
                c = cur_cost
                if best_cost["v"] is None or c < best_cost["v"]:
                    best_cost["v"] = c
                    best_assign["v"] = assign[:]
            return
        for i in range(n):
            if i == last or d in unavailable[i]:
                continue
            if (i, last) in forbidden:
                continue
            if counts[i] >= max_shift[i] or counts[i] + (days - d) < min_shift[i]:
                continue
            nc = cur_cost + costs[i][d]
            if best_cost["v"] is not None and nc >= best_cost["v"]:
                continue
            counts[i] += 1
            assign[d] = i
            dfs(d + 1, i, nc)
            counts[i] -= 1

    dfs(0, -1, 0)
    if best_assign["v"] is None:
        return None

    # second pass: minimize spread among solutions with minimal cost
    spread_best = {"spread": None, "assign": None}
    counts = [0] * n
    assign = [0] * days

    def dfs2(d, last, cur_cost):
        if cur_cost > best_cost["v"]:
            return
        if d == days:
            if all(min_shift[i] <= counts[i] <= max_shift[i] for i in range(n)) and cur_cost == best_cost["v"]:
                sp = max(counts) - min(counts)
                if spread_best["spread"] is None or sp < spread_best["spread"]:
                    spread_best["spread"] = sp
                    spread_best["assign"] = assign[:]
            return
        for i in range(n):
            if i == last or d in unavailable[i]:
                continue
            if (i, last) in forbidden:
                continue
            if counts[i] >= max_shift[i] or counts[i] + (days - d) < min_shift[i]:
                continue
            nc = cur_cost + costs[i][d]
            if nc > best_cost["v"]:
                continue
            counts[i] += 1
            assign[d] = i
            dfs2(d + 1, i, nc)
            counts[i] -= 1

    dfs2(0, -1, 0)
    if spread_best["assign"] is not None:
        return [people[i]["name"] for i in spread_best["assign"]]
    return [people[i]["name"] for i in best_assign["v"]]


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        problem = json.load(f)
    result = solve(problem)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
