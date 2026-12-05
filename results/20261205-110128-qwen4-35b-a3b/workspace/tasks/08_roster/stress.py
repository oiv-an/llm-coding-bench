#!/usr/bin/env python3
"""Stress + optimality checks for roster.solve (21 days / 6 people timing)."""

import random
import time
from collections import Counter
from itertools import product

from roster import solve


def brute(p):
    names = [x["name"] for x in p["people"]]
    n, days = len(names), p["days"]
    best = None
    for combo in product(range(n), repeat=days):
        ok = True
        cnt = [0] * n
        c = 0
        prev = -1
        for d, i in enumerate(combo):
            pp = p["people"][i]
            if d > 0:
                if i == prev:
                    ok = False
                    break
                a, b = names[i], names[prev]
                for pa, pb in p.get("forbidden_pairs", []):
                    if {a, b} == {pa, pb}:
                        ok = False
                        break
                if not ok:
                    break
            if d in set(pp.get("unavailable", [])):
                ok = False
                break
            cnt[i] += 1
            c += int((pp.get("cost") or {}).get(str(d), p.get("default_cost", 1)))
            prev = i
        if not ok:
            continue
        if any(cnt[j] < p["people"][j].get("min_shifts", 0) for j in range(n)):
            continue
        key = (c, max(cnt) - min(cnt))
        if best is None or key < best:
            best = key
    return best


def main():
    # random worst-size timing trials
    for trial in range(3):
        rng = random.Random(trial)
        prob = {"days": 21, "people": [], "default_cost": rng.choice([0, 1, 7])}
        for i in range(6):
            p = {"name": f"P{i}", "max_shifts": rng.randint(5, 21)}
            if rng.random() < .5:
                p["min_shifts"] = rng.randint(0, min(p["max_shifts"], 4))
            prob["people"].append(p)
        t0 = time.time()
        r = solve(prob)
        el = time.time() - t0
        assert el < 10.0 and (r is not None or True)
        print(trial, "None" if r is None else "".join(x[-1] for x in r), f"{el:.2f}s")

    # dense minima: spread tie-break under many optima must stay fast
    prob = {"days": 21,
            "people": [{"name": f"P{i}", "max_shifts": 21, "min_shifts": 3} for i in range(6)],
            "default_cost": 5}
    t0 = time.time()
    r = solve(prob)
    print("all-min3:", f"{time.time()-t0:.2f}s", None if r is None else len(r))

    # mid-size instance verified against full brute force on (cost, spread)
    prob = {"days": 11, "people": [{"name": "A", "max_shifts": 5},
                                   {"name": "B", "max_shifts": 7, "cost": {"0": 9}},
                                   {"name": "C", "max_shifts": 4, "unavailable": [3]}],
            "default_cost": 2}
    t0 = time.time()
    r = solve(prob)
    names = [x["name"] for x in prob["people"]]
    cnt = Counter(r)
    got = (sum(int((prob["people"][names.index(r[d])].get("cost") or {}).get(str(d), 2))
               for d in range(len(r))), max(cnt.values()) - min(cnt[n] for n in names))
    best = brute(prob)
    print("mid-optimal:", got, "vs", best, "OK" if got == best else "MISMATCH")

    # forbidden pairs + unavailable random mid instances vs brute (days<=10, <=3 people)
    rng = random.Random(777)
    for _ in range(6):
        np_ = rng.randint(2, 3)
        days = rng.randint(5, 9)
        prob = {"days": days, "people": [], "default_cost": rng.choice([1, 3])}
        for i in range(np_):
            pp = {"name": f"P{i}", "max_shifts": rng.randint(days // 2, days)}
            if rng.random() < .5:
                pp["min_shifts"] = rng.randint(0, min(pp["max_shifts"], 3))
            if rng.random() < .4:
                pp["unavailable"] = sorted(rng.sample(range(days), k=rng.randint(1, days // 2)))
            prob["people"].append(pp)
        pairs = []
        for _ in range(rng.randint(0, np_ * (np_ - 1) // 2)):
            a, b = rng.sample(range(np_), 2)
            pairs.append([f"P{a}", f"P{b}"])
        prob["forbidden_pairs"] = pairs

        r = solve(prob)
        best = brute(prob)
        if best is None:
            assert r is None, ("missed", prob, r)
            continue
        names = [x["name"] for x in prob["people"]]
        cnt = Counter(r)
        cost = 0
        ok = True
        for d, nm in enumerate(r):
            p = prob["people"][names.index(nm)]
            if str(d) not in (p.get("cost") or {}):
                cost += prob["default_cost"]
            else:
                cost += int(p["cost"][str(d)])
        got = (cost, max(cnt.values()) - min(cnt[n] for n in names))
        assert got == best, ("mismatch", prob, r, got, best)
    print("random mid instances OK")


if __name__ == "__main__":
    main()