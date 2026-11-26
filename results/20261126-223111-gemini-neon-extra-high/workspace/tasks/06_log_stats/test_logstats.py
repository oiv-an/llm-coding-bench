import json
import os
import subprocess
import sys
from logstats import analyze


def _mk_line(ip, ts_str, req="GET / HTTP/1.1", status="200", size="100"):
    return f'{ip} - - [{ts_str}] "{req}" {status} {size} "-" "curl/8.0"\n'


def test_sample_file_and_cli():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    log_path = os.path.join(base_dir, "data", "access.log")

    with open(log_path, "r", encoding="utf-8") as f:
        res = analyze(f)

    assert res["total"] == 160, f"Expected 160, got {res['total']}"
    assert res["bad_lines"] == 6, f"Expected 6, got {res['bad_lines']}"
    assert set(res["status_classes"].keys()) == {"2xx", "3xx", "4xx", "5xx"}
    # 1xx lines exist in access.log so sum(status_classes) < total
    assert sum(res["status_classes"].values()) < res["total"]
    # Burst for 192.0.2.250 at 11:00:00Z..11:00:58Z with 10 requests
    bursts_250 = [b for b in res["bursts"] if b["ip"] == "192.0.2.250"]
    assert bursts_250 == [
        {
            "ip": "192.0.2.250",
            "start": "2026-03-10T11:00:00Z",
            "end": "2026-03-10T11:00:58Z",
            "count": 10,
        }
    ], f"Got bursts: {res['bursts']}"

    # CLI check
    proc = subprocess.run(
        [sys.executable, os.path.join(base_dir, "logstats.py"), log_path],
        capture_output=True,
        text=True,
        check=True,
    )
    cli_res = json.loads(proc.stdout)
    assert cli_res == res


def test_empty_and_all_bad():
    res = analyze([])
    assert res == {
        "total": 0,
        "bad_lines": 0,
        "status_classes": {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0},
        "top_paths": [],
        "top_ips": [],
        "bytes": 0,
        "error_rate": 0.0,
        "bursts": [],
    }
    res2 = analyze(["", "garbage", '1.2.3.4 - - [99/Mar/2026:00:00:00 +0000] "GET / HTTP/1.1" 200 1 "-" "-"'])
    assert res2["total"] == 0
    assert res2["bad_lines"] == 3
    assert res2["error_rate"] == 0.0


def test_bursts_adjacent_vs_overlapping():
    # Two disjoint bursts touching at index boundary (b1+1 == a2): must stay separate!
    lines = [
        _mk_line("1.1.1.1", "10/Mar/2026:10:00:00 +0000"),
        _mk_line("1.1.1.1", "10/Mar/2026:10:00:10 +0000"),
        _mk_line("1.1.1.1", "10/Mar/2026:10:00:20 +0000"),
        # gap > 60s from 10:00:00..10:00:20
        _mk_line("1.1.1.1", "10/Mar/2026:10:02:00 +0000"),
        _mk_line("1.1.1.1", "10/Mar/2026:10:02:10 +0000"),
        _mk_line("1.1.1.1", "10/Mar/2026:10:02:20 +0000"),
    ]
    res = analyze(lines, window_seconds=30, threshold=3)
    assert res["bursts"] == [
        {"ip": "1.1.1.1", "start": "2026-03-10T10:00:00Z", "end": "2026-03-10T10:00:20Z", "count": 3},
        {"ip": "1.1.1.1", "start": "2026-03-10T10:02:00Z", "end": "2026-03-10T10:02:20Z", "count": 3},
    ]

    # Transitive chain of dense windows:
    # t = [0, 10, 20, 35, 50, 65] with window=30, threshold=3:
    # k=0: [0, 2] (0..20) dense
    # k=1: [1, 3] (10..35, span 25) dense -> merges [0, 3]
    # k=2: [2, 4] (20..50, span 30) dense -> merges [0, 4]
    # k=3: [3, 5] (35..65, span 30) dense -> merges [0, 5]
    chain = [
        _mk_line("2.2.2.2", "10/Mar/2026:10:01:05 +0000"),  # out of order!
        _mk_line("2.2.2.2", "10/Mar/2026:10:00:00 +0000"),
        _mk_line("2.2.2.2", "10/Mar/2026:10:00:20 +0000"),
        _mk_line("2.2.2.2", "10/Mar/2026:10:00:10 +0000"),
        _mk_line("2.2.2.2", "10/Mar/2026:10:00:50 +0000"),
        _mk_line("2.2.2.2", "10/Mar/2026:10:00:35 +0000"),
    ]
    res2 = analyze(chain, window_seconds=30, threshold=3)
    assert res2["bursts"] == [
        {"ip": "2.2.2.2", "start": "2026-03-10T10:00:00Z", "end": "2026-03-10T10:01:05Z", "count": 6}
    ]

    # Boundary exact equality (b1 + 1 == a2) even when time gap between t[b1] and t[a2] is small,
    # e.g. t = [0, 1, 2, 11, 12, 13], window=5, threshold=3:
    # k=0 -> [0,2], k=1 -> [1,2] (not dense), k=2 -> [2,2], k=3 -> [3,5] -> separate!
    close = [
        _mk_line("3.3.3.3", f"10/Mar/2026:10:00:{sec:02d} +0000")
        for sec in (0, 1, 2, 11, 12, 13)
    ]
    res3 = analyze(close, window_seconds=5, threshold=3)
    assert len(res3["bursts"]) == 2
    assert res3["bursts"][0]["count"] == 3
    assert res3["bursts"][1]["count"] == 3


def test_sorting_ties_and_1xx():
    lines = [
        _mk_line("b.ip", "10/Mar/2026:10:00:00 +0000", "GET /b?x=1 HTTP/1.1", "101", "10"),
        _mk_line("a.ip", "10/Mar/2026:10:00:00 +0000", "GET /a?y=2 HTTP/1.1", "404", "-"),
        _mk_line("c.ip", "10/Mar/2026:10:00:00 +0000", "GET /c HTTP/1.1", "500", "20"),
    ]
    res = analyze(lines, window_seconds=60, threshold=1)
    assert res["total"] == 3
    assert res["bytes"] == 30
    assert res["status_classes"] == {"2xx": 0, "3xx": 0, "4xx": 1, "5xx": 1}
    assert res["error_rate"] == round(2 / 3, 4)
    assert res["top_paths"] == [["/a", 1], ["/b", 1], ["/c", 1]]
    assert res["top_ips"] == [["a.ip", 1], ["b.ip", 1], ["c.ip", 1]]
    assert [b["ip"] for b in res["bursts"]] == ["a.ip", "b.ip", "c.ip"]


if __name__ == "__main__":
    test_sample_file_and_cli()
    test_empty_and_all_bad()
    test_bursts_adjacent_vs_overlapping()
    test_sorting_ties_and_1xx()
    print("Task 06: ALL TESTS PASSED")
