#!/usr/bin/env python3
"""Access-log statistics and request-burst detection (task 06).

Streaming parser: memory is proportional to the number of distinct
IPs / paths plus per-IP request times only. Python stdlib only.
"""

from __future__ import annotations

import json
import re
import sys
from bisect import bisect_right
from collections import Counter
from datetime import datetime, timezone

# combined log format: ip - - [time] "METHOD PATH PROTO" status size "ref" "agent"
LINE_RE = re.compile(
    r'^(?P<ip>\S+)\s+\S+\s+\S+\s+'
    r'\[(?P<time>[^\]]+)\]\s+'
    r'"(?P<request>[^"]*)"\s+'
    r'(?P<status>\d+)\s+'
    r'(?P<size>-|\d+)'
    r'(?:\s+"[^"]*"\s+"[^"]*")?'
    r'\s*$'
)

TIME_FMT = "%d/%b/%Y:%H:%M:%S %z"


def _parse_line(line: str):
    """Return (ip, epoch_seconds, status, path, size_bytes) or None if bad."""
    m = LINE_RE.match(line)
    if not m:
        return None

    status = int(m.group("status"))
    if not (100 <= status <= 599):
        # invalid numeric status -> broken line, even if shape matches
        return None

    # request must consist of exactly three parts (method, path, protocol)
    parts = m.group("request").split()
    if len(parts) != 3:
        return None

    try:
        dt = datetime.strptime(m.group("time"), TIME_FMT)
    except ValueError:
        return None

    status = int(m.group("status"))
    if not (100 <= status <= 599):
        return None

    size_raw = m.group("size")
    size = 0 if size_raw == "-" else int(size_raw)

    path = parts[1].split("?", 1)[0]
    return m.group("ip"), dt.timestamp(), status, path, size


def analyze(lines, window_seconds: int = 60, threshold: int = 5) -> dict:
    total = 0
    bad_lines = 0
    status_classes = Counter()  # only 2xx..5xx
    path_counts = Counter()
    ip_counts = Counter()
    total_bytes = 0
    ip_times = {}  # ip -> list of epoch seconds (only times per IP)

    for line in lines:
        parsed = _parse_line(line.rstrip("\n"))
        if parsed is None:
            bad_lines += 1
            continue

        ip, ts, status, path, size = parsed
        total += 1
        if status >= 200:
            status_classes[f"{status // 100}xx"] += 1
        # 1xx counts into `total` only
        path_counts[path] += 1
        ip_counts[ip] += 1
        total_bytes += size
        times = ip_times.get(ip)
        if times is None:
            ip_times[ip] = [ts]
        else:
            times.append(ts)

    def top5(counts: Counter):
        return [[value, count] for value, count in
                sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]]

    error_rate = 0.0
    if total > 0:
        errors = status_classes.get("4xx", 0) + status_classes.get("5xx", 0)
        error_rate = round(errors / total, 4)

    bursts = []
    fmt_utc = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")
    for ip in ip_times:
        ts_list = sorted(ip_times[ip])
        n = len(ts_list)
        # dense windows [k, j(k)] via two pointers / bisect
        intervals = []
        for k in range(n):
            limit = ts_list[k] + window_seconds
            j = bisect_right(ts_list, limit) - 1
            if j - k + 1 >= threshold:
                intervals.append((k, j))
        # merge intervals sharing at least one index (touching is NOT merging)
        merged = []
        for a, b in intervals:  # generated with non-decreasing starts
            if merged and a <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b))
            else:
                merged.append((a, b))
        for a, b in merged:
            bursts.append({
                "ip": ip,
                "start": fmt_utc(ts_list[a]),
                "end": fmt_utc(ts_list[b]),
                "count": b - a + 1,
            })

    bursts.sort(key=lambda x: (x["start"], x["ip"]))

    return {
        "total": total,
        "bad_lines": bad_lines,
        "status_classes": {k: status_classes.get(k, 0)
                           for k in ("2xx", "3xx", "4xx", "5xx")},
        "top_paths": top5(path_counts),
        "top_ips": top5(ip_counts),
        "bytes": total_bytes,
        "error_rate": error_rate,
        "bursts": bursts,
    }


def main(argv):
    if len(argv) < 2:
        print("usage: python3 logstats.py <access.log> [window_seconds] [threshold]",
              file=sys.stderr)
        return 1
    path = argv[1]
    window = int(argv[2]) if len(argv) > 2 else 60
    threshold = int(argv[3]) if len(argv) > 3 else 5

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        result = analyze(f, window_seconds=window, threshold=threshold)

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))