#!/usr/bin/env python3
import json
import sys
from functools import lru_cache


def solve(problem: dict) -> list[str] | None:
    days = problem['days']
    people = problem['people']
    default_cost = problem.get('default_cost', 1)
    forbidden_pairs = problem.get('forbidden_pairs', [])
    
    # индексы имён
    name_to_idx = {p['name']: i for i, p in enumerate(people)}
    n = len(people)
    
    # предподсчёт: доступность и стоимость
    available = [[True] * days for _ in range(n)]
    cost = [[default_cost] * days for _ in range(n)]
    
    for i, p in enumerate(people):
        for d in p.get('unavailable', []):
            available[i][d] = False
        for day_str, c in p.get('cost', {}).items():
            d = int(day_str)
            cost[i][d] = c
    
    # ограничения смен
    min_shifts = [p.get('min_shifts', 0) for p in people]
    max_shifts = [p['max_shifts'] for p in people]
    
    forbidden_pairs_idx = []
    for a, b in forbidden_pairs:
        forbidden_pairs_idx.append((name_to_idx[a], name_to_idx[b]))
    
    # состояние: день, количество смен у каждого человека, предыдущий дежурный
    # для мемоизации используем кортеж
    INF = 10**9
    
    @lru_cache(maxsize=None)
    def dfs(day, shifts_tuple, prev_person):
        if day == days:
            # проверяем min_shifts
            for i in range(n):
                if shifts_tuple[i] < min_shifts[i]:
                    return INF, INF, None
            # вычисляем разницу между наибольшим и наименьшим числом смен
            max_s = max(shifts_tuple)
            min_s = min(shifts_tuple)
            diff = max_s - min_s
            return 0, diff, []  # стоимость 0, разница, пустой график
        
        best_cost = INF
        best_diff = INF
        best_plan = None
        
        for p in range(n):
            if not available[p][day]:
                continue
            # нельзя дежурить два дня подряд
            if prev_person == p:
                continue
            # проверка forbidden_pairs: если prev_person и p запрещены как пара
            if prev_person is not None:
                if (prev_person, p) in forbidden_pairs_idx or (p, prev_person) in forbidden_pairs_idx:
                    continue
            # проверка max_shifts
            if shifts_tuple[p] >= max_shifts[p]:
                continue
            
            new_shifts = list(shifts_tuple)
            new_shifts[p] += 1
            new_shifts_tuple = tuple(new_shifts)
            
            sub_cost, sub_diff, sub_plan = dfs(day + 1, new_shifts_tuple, p)
            total_cost = sub_cost + cost[p][day]
            total_diff = sub_diff
            
            # сравниваем по стоимости, затем по разнице
            if (total_cost < best_cost) or (total_cost == best_cost and total_diff < best_diff):
                best_cost = total_cost
                best_diff = total_diff
                if sub_plan is not None:
                    best_plan = [people[p]['name']] + sub_plan
                else:
                    best_plan = None
        
        if best_plan is None:
            return INF, INF, None
        return best_cost, best_diff, best_plan
    
    initial_shifts = tuple(0 for _ in range(n))
    cost_val, diff_val, plan = dfs(0, initial_shifts, None)
    if cost_val >= INF:
        return None
    return plan


def main():
    if len(sys.argv) != 2:
        print('Usage: python3 roster.py problem.json')
        sys.exit(1)
    
    with open(sys.argv[1], 'r', encoding='utf-8') as f:
        problem = json.load(f)
    
    result = solve(problem)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()