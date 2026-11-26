import json
import sys


def solve(problem):
    days = problem['days']
    people = problem['people']
    n = len(people)
    default_cost = problem.get('default_cost', 1)
    forbidden = set()
    for pair in problem.get('forbidden_pairs', []):
        forbidden.add(frozenset(pair))

    names = [p['name'] for p in people]
    idx = {p['name']: i for i, p in enumerate(people)}
    max_shifts = [p['max_shifts'] for p in people]
    min_shifts = [p.get('min_shifts', 0) for p in people]
    unavailable = [set(p.get('unavailable', [])) for p in people]
    cost = [[default_cost] * days for _ in range(n)]
    for i, p in enumerate(people):
        for d_str, c in p.get('cost', {}).items():
            cost[i][int(d_str)] = c

    def forbidden_pair(i, j):
        return frozenset((names[i], names[j])) in forbidden

    # quick feasibility check for min_shifts
    if sum(max_shifts) < days:
        return None

    best = [None]  # (total_cost, max_min_diff, schedule)

    def backtrack(day, prev, counts, total, sched):
        if best[0] is not None and total > best[0][0]:
            return
        if day == days:
            for i in range(n):
                if counts[i] < min_shifts[i]:
                    return
            diff = max(counts) - min(counts)
            if best[0] is None or total < best[0][0] or (total == best[0][0] and diff < best[0][1]):
                best[0] = (total, diff, sched[:])
            return
        # remaining capacity check
        remaining = days - day
        cap = 0
        for i in range(n):
            add = max_shifts[i] - counts[i]
            if add > 0:
                # consecutive restriction reduces capacity roughly by half
                cap += min(add, (remaining + 1) // 2)
        if cap < remaining:
            return

        order = sorted(range(n), key=lambda i: cost[i][day])
        for i in order:
            if day in unavailable[i]:
                continue
            if counts[i] >= max_shifts[i]:
                continue
            if prev == i:
                continue
            if prev != -1 and forbidden_pair(prev, i):
                continue
            counts[i] += 1
            sched.append(names[i])
            backtrack(day + 1, i, counts, total + cost[i][day], sched)
            sched.pop()
            counts[i] -= 1

    backtrack(0, -1, [0] * n, 0, [])
    return best[0][2] if best[0] is not None else None


if __name__ == '__main__':
    with open(sys.argv[1], 'r', encoding='utf-8') as f:
        problem = json.load(f)
    result = solve(problem)
    print(json.dumps(result, ensure_ascii=False))
