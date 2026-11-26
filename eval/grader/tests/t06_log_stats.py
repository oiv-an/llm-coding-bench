import json
import os
import random
import subprocess
import sys
import time
import tracemalloc
from datetime import datetime, timedelta, timezone

from _h import check, eq, fatal, finish, load_module, task_dir

try:
    _m = load_module("logstats.py", "logstats_under_test")
except Exception as e:  # noqa: BLE001
    fatal(f"import logstats.py failed: {e}", 1)


class _JsonView:
    """The spec defines the result as JSON, so compare after a JSON round-trip
    (tuples and lists are the same thing in JSON)."""

    @staticmethod
    def analyze(*a, **kw):
        return json.loads(json.dumps(_m.analyze(*a, **kw)))


m = _JsonView()

LOG = os.path.join(task_dir(), "data", "access.log")
EXP_SAMPLE_HEAD = {
    "total": 160, "bad_lines": 6,
    "status_classes": {"2xx": 104, "3xx": 11, "4xx": 16, "5xx": 19},
    "top_paths": [["/api/items", 51], ["/api/orders", 27], ["/static/app.js", 26], ["/login", 21], ["/favicon.ico", 20]],
    "top_ips": [["198.51.100.23", 38], ["203.0.113.7", 37], ["192.0.2.44", 31], ["203.0.113.99", 25], ["10.0.0.5", 19]],
    "bytes": 388868, "error_rate": 0.2188,
}
EXP_BURSTS = [
    {"ip": "203.0.113.99", "start": "2026-03-10T10:55:03Z", "end": "2026-03-10T10:55:40Z", "count": 5},
    {"ip": "198.51.100.23", "start": "2026-03-10T10:57:27Z", "end": "2026-03-10T10:58:21Z", "count": 5},
    {"ip": "203.0.113.7", "start": "2026-03-10T10:57:36Z", "end": "2026-03-10T10:59:29Z", "count": 8},
    {"ip": "192.0.2.250", "start": "2026-03-10T11:00:00Z", "end": "2026-03-10T11:00:58Z", "count": 10},
    {"ip": "198.51.100.23", "start": "2026-03-10T11:08:24Z", "end": "2026-03-10T11:09:42Z", "count": 7},
]
EXP_BURSTS_30_4 = [
    {"ip": "203.0.113.99", "start": "2026-03-10T10:55:23Z", "end": "2026-03-10T10:55:40Z", "count": 4},
    {"ip": "192.0.2.250", "start": "2026-03-10T11:00:00Z", "end": "2026-03-10T11:00:58Z", "count": 10},
    {"ip": "198.51.100.23", "start": "2026-03-10T11:08:45Z", "end": "2026-03-10T11:09:09Z", "count": 4},
]

try:
    with open(LOG, encoding="utf-8") as f:
        R = m.analyze(f)
except Exception as e:  # noqa: BLE001
    R = e
for k, v in EXP_SAMPLE_HEAD.items():
    check(f"sample {k}", lambda k=k, v=v: eq(R[k], v) if isinstance(R, dict) else f"error {R!r}")
check("sample bursts", lambda: eq(R["bursts"], EXP_BURSTS) if isinstance(R, dict) else f"error {R!r}")
check("sample bursts w=30 t=4", lambda: eq(m.analyze(open(LOG, encoding="utf-8"), 30, 4)["bursts"], EXP_BURSTS_30_4))


def cli():
    p = subprocess.run([sys.executable, os.path.join(task_dir(), "logstats.py"), LOG, "30", "4"],
                       capture_output=True, text=True, timeout=30)
    return eq(json.loads(p.stdout)["bursts"], EXP_BURSTS_30_4)


check("CLI with args", cli)

T0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


def L(ip, sec, path="/", st=200, size="10", tz=0, req=None):
    t = (T0 + timedelta(seconds=sec)).astimezone(timezone(timedelta(hours=tz)))
    r = req if req is not None else f"GET {path} HTTP/1.1"
    return f'{ip} - - [{t.strftime("%d/%b/%Y:%H:%M:%S %z")}] "{r}" {st} {size} "-" "ua"\n'


check("empty input", lambda: eq(m.analyze([]), {
    "total": 0, "bad_lines": 0, "status_classes": {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0},
    "top_paths": [], "top_ips": [], "bytes": 0, "error_rate": 0.0, "bursts": []}))


def bad_lines():
    lines = [
        "", "\n", "junk\n",
        L("1.1.1.1", 0, req="GET /"),
        L("1.1.1.1", 0, st="2OO"),
        L("1.1.1.1", 0, st=600),
        L("1.1.1.1", 0, st=99),
        L("1.1.1.1", 0)[:30],
        L("1.1.1.1", 0, size="abc"),
        L("1.1.1.1", 0, st=101, size="-"),
        L("1.1.1.1", 0, st=599),
        L("1.1.1.1", 0, path="/a?x=1&y=2"),
    ]
    r = m.analyze(lines)
    return eq((r["total"], r["bad_lines"], r["status_classes"], r["bytes"], r["top_paths"], r["error_rate"]),
              (3, 9, {"2xx": 1, "3xx": 0, "4xx": 0, "5xx": 1}, 20, [["/", 2], ["/a", 1]], 0.3333))


check("bad lines and 1xx", bad_lines)


def ties():
    lines = [L("b", 0, "/z"), L("a", 0, "/y"), L("c", 0, "/x"), L("a", 0, "/x"), L("b", 0, "/y"), L("c", 0, "/z"),
             L("d", 0, "/w"), L("e", 0, "/v"), L("f", 0, "/u")]
    r = m.analyze(lines)
    return eq((r["top_ips"], r["top_paths"]),
              ([["a", 2], ["b", 2], ["c", 2], ["d", 1], ["e", 1]], [["/x", 2], ["/y", 2], ["/z", 2], ["/u", 1], ["/v", 1]]))


check("top ties", ties)


def burst_basic():
    # 5 requests within exactly 60s inclusive -> burst; tz mixed and shuffled
    secs = [0, 10, 20, 30, 60]
    lines = [L("9.9.9.9", s, tz=(3 if i % 2 else -5)) for i, s in enumerate(secs)]
    lines.reverse()
    r = m.analyze(lines)
    return eq(r["bursts"], [{"ip": "9.9.9.9", "start": "2026-01-01T12:00:00Z", "end": "2026-01-01T12:01:00Z", "count": 5}])


check("burst inclusive window + tz + order", burst_basic)


def burst_not():
    secs = [0, 10, 20, 30, 61]
    r = m.analyze([L("9.9.9.9", s) for s in secs])
    return eq(r["bursts"], [])


check("no burst at 61s", burst_not)


def burst_merge_and_split():
    # dense window [0..60] (5 req), then [50..110] overlaps by index -> merged
    a = [0, 10, 20, 30, 50, 70, 75, 110]
    # separate burst far away; adjacent-but-not-overlapping case:
    b = [1000, 1001, 1002, 1003, 1004, 1100, 1101, 1102, 1103, 1104]
    r = m.analyze([L("7.7.7.7", s) for s in a + b], 60, 5)
    exp = [
        {"ip": "7.7.7.7", "start": "2026-01-01T12:00:00Z", "end": "2026-01-01T12:01:15Z", "count": 7},
        {"ip": "7.7.7.7", "start": "2026-01-01T12:16:40Z", "end": "2026-01-01T12:16:44Z", "count": 5},
        {"ip": "7.7.7.7", "start": "2026-01-01T12:18:20Z", "end": "2026-01-01T12:18:24Z", "count": 5},
    ]
    return eq(r["bursts"], exp)


check("burst merge and split", burst_merge_and_split)


def burst_tail_not_included():
    # dense window [0..4] with threshold 3, window 5; request at 100 alone
    r = m.analyze([L("x", s) for s in [0, 1, 2, 3, 9, 100]], 5, 3)
    # k=0: j=3 (t<=5) -> [0,3]; k=1: j=3; k=2: j=3 ; k=3: [3..4]? t=3..8 -> only idx3 => no
    return eq(r["bursts"], [{"ip": "x", "start": "2026-01-01T12:00:00Z", "end": "2026-01-01T12:00:03Z", "count": 4}])


check("burst tail not included", burst_tail_not_included)


def burst_same_second_and_sort():
    lines = [L("b", 5)] * 3 + [L("a", 5)] * 3 + [L("c", 1)] * 3
    r = m.analyze(lines, 0, 3)
    return eq([(x["ip"], x["count"]) for x in r["bursts"]], [("c", 3), ("a", 3), ("b", 3)])


check("burst same second, window 0, sort", burst_same_second_and_sort)


def big_stream():
    # generator of 300k lines; memory must stay small (no list of lines)
    n = 300_000
    ips = [f"10.0.{i // 256}.{i % 256}" for i in range(50)]
    rnd = random.Random(7)

    def gen():
        for i in range(n):
            yield L(ips[i % 50], i // 10, path=f"/p{rnd.randint(0, 20)}?q={i}", size=str(i % 1000))

    tracemalloc.start()
    t = time.time()
    r = m.analyze(gen(), 60, 1000)
    dt = time.time() - t
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    if r["total"] != n:
        return f"total {r['total']}"
    if dt > 60:
        return f"too slow {dt:.1f}s"
    if peak > 80 * 1024 * 1024:
        return f"peak memory {peak / 1e6:.0f} MB"
    return eq(r["bytes"], sum(i % 1000 for i in range(n)))


check("large streamed input", big_stream)
finish()
