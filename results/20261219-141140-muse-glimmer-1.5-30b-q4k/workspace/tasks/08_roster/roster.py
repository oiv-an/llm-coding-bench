import json
import sys
from functools import lru_cache


def solve(problem: dict) -> list[str] | None:
    days = problem["days"]
    people = problem["people"]
    default_cost = problem.get("default_cost", 1)
    forbidden = problem.get("forbidden_pairs", []) or []

    names = [p["name"] for p in people]
    index = {n: i for i, n in enumerate(names)}
    n = len(people)

    max_shifts = [p["max_shifts"] for p in people]
    min_shifts = [p.get("min_shifts", 0) for p in people]
    unavailable = [set(p.get("unavailable", []) or []) for p in people]
    costs = []
    for p in people:
        cmap = p.get("cost", {}) or {}
        costs.append([cmap.get(str(d), default_cost) for d in range(days)])

    forbidden_adj = [set() for _ in range(n)]
    for a, b in forbidden:
        if a in index and b in index:
            forbidden_adj[index[a]].add(index[b])
            forbidden_adj[index[b]].add(index[a])

    if days == 0:
        return []

    # Quick feasibility: min_shifts sum vs days, max sum
    if sum(min_shifts) > days or sum(max_shifts) < days:
        return None

    # DP over (day, prev_person, counts tuple). counts capped at max_shifts.
    # We need min cost first, then min spread (max-min over ALL people incl. zeros).
    # State space: 21 * 7 * product(max+1) worst case 6^... but with caps and
    # pruning by feasibility it is manageable for typical tests; use memo returning
    # best (cost, assignment_tuple) from state, with a remaining-min-feasibility prune.
    from functools import lru_cache

    # Precompute suffix availability count per person (days from d onward where available)
    avail_suffix = [[0] * (days + 1) for _ in range(n)]
    for d in range(days - 1, -1, -1):
        for i in range(n):
            avail_suffix[i][d] = avail_suffix[i][d + 1] + (0 if d in unavailable[i] else 1)

    @lru_cache(maxsize=None)
    def search(d, prev, counts):
        if d == days:
            if all(counts[i] >= min_shifts[i] for i in range(n)):
                return (0, ())
            return None
        # Prune: remaining days must allow reaching min_shifts
        remaining = days - d
        for i in range(n):
            if counts[i] + avail_suffix[i][d] < min_shifts[i]:
                return None
            if counts[i] > max_shifts[i]:
                return None
        if sum(min_shifts[i] - counts[i] for i in range(n) if counts[i] < min_shifts[i]) > remaining:
            return None
        best = None
        for i in range(n):
            if d in unavailable[i]:
                continue
            if i == prev:
                continue
            if prev != -1 and prev in forbidden_adj[i]:
                continue
            if counts[i] >= max_shifts[i]:
                continue
            new_counts = list(counts)
            new_counts[i] += 1
            sub = search(d + 1, i, tuple(new_counts))
            if sub is None:
                continue
            cand_cost = costs[i][d] + sub[0]
            cand = (cand_cost, (i,) + sub[1])
            if best is None or cand[0] < best[0]:
                best = cand
        return best

    result = search(0, -1, tuple([0] * n))
    if result is None:
        return None
    # result is min cost; but spec also wants min spread among min-cost solutions.
    # Do a second pass: enumerate all min-cost solutions via DP that tracks best spread.
    # Simpler: DP over same state returning (cost, spread_of_partial?) is wrong because
    # spread depends on final counts. Instead do DFS collecting min-cost solutions with
    # branch-and-bound using the memoized min-cost-to-go from `search`.
    best_cost = result[0]

    # Precompute min cost-to-go via search() for pruning.
    best_assignment = None
    best_spread = None

    # Use iterative deepening DFS with cost bound = best_cost, track final counts spread.
    # To keep it fast, use recursion with memo of visited states at their best-so-far
    # accumulated cost? Since search() gives exact remaining min cost, prune when
    # accumulated + search(...) > best_cost, and require == best_cost at end.
    sys.setrecursionlimit(10000)

    def dfs(d, prev, counts, acc_cost, path):
        nonlocal best_assignment, best_spread
        if d == days:
            if acc_cost != best_cost:
                return
            if all(counts[i] >= min_shifts[i] for i in range(n)):
                spread = max(counts) - min(counts)
                if best_spread is None or spread < best_spread:
                    best_spread = spread
                    best_assignment = list(path)
            return
        sub = search(d, prev, counts)
        if sub is None or acc_cost + sub[0] > best_cost:
            return
        for i in range(n):
            if d in unavailable[i] or i == prev or counts[i] >= max_shifts[i]:
                continue
            if prev != -1 and prev in forbidden_adj[i]:
                continue
            new_counts = list(counts)
            new_counts[i] += 1
            # prune: exact remaining cost must still allow total == best_cost
            rest = search(d + 1, i, tuple(new_counts))
            if rest is None:
                continue
            if acc_cost + costs[i][d] + rest[0] != best_cost:
                continue
            dfs(d + 1, i, tuple(new_counts), acc_cost + costs[i][d], path + [i])

    dfs(0, -1, tuple([0] * n), 0, [])
    if best_assignment is None:
        # Fall back to the first min-cost solution found by search()
        return [names[i] for i in result[1]]
    return [names[i] for i in best_assignment]


def main(argv):
    if len(argv) != 1:
        print("Usage: roster.py problem.json", file=sys.stderr)
        sys.exit(1)
    with open(argv[0], encoding="utf-8") as f:
        problem = json.load(f)
    print(json.dumps(solve(problem), ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:])
