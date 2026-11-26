import random
from logstats import _bursts_for, analyze


def brute(times, w, th):
    t = sorted(times)
    n = len(t)
    segs = []
    for k in range(n):
        j = max(i for i in range(n) if t[i] - t[k] <= w)
        if j - k + 1 >= th:
            segs.append([k, j])
    merged = []
    for a, b in segs:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return [(t[a], t[b], b - a + 1) for a, b in merged]


random.seed(1)
for _ in range(3000):
    n = random.randint(0, 25)
    ts = [random.randint(0, 200) for _ in range(n)]
    w = random.randint(0, 40)
    th = random.randint(1, 8)
    assert _bursts_for(list(ts), w, th) == brute(ts, w, th), (ts, w, th)

with open("data/access.log", encoding="utf-8") as f:
    r = analyze(f)
print(r["total"], r["bad_lines"], r["status_classes"], r["error_rate"])
print(r["bursts"])
print(analyze([])["error_rate"], analyze(iter(["", "x\n"]))["bad_lines"])
print("ok")
