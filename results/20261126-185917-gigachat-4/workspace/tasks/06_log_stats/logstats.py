#!/usr/bin/env python3
import json
import re
import sys
from collections import defaultdict
from datetime import datetime

LINE_RE = re.compile(
    r'^(\S+) \S+ \S+ \[([^\]]+)\] "([^"]*)" (\d{3}) (\S+) "([^"]*)" "([^"]*)"'
)


def _parse_dt(s):
    return datetime.strptime(s, "%d/%b/%Y:%H:%M:%S %z")


def _fmt_dt(dt):
    return dt.astimezone(__import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def analyze(lines, window_seconds=60, threshold=5):
    total = 0
    bad = 0
    status = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
    path_counts = defaultdict(int)
    ip_counts = defaultdict(int)
    bytes_sum = 0
    ip_times = defaultdict(list)

    for raw in lines:
        line = raw.rstrip("\n")
        if not line.strip():
            bad += 1
            continue
        m = LINE_RE.match(line)
        if not m:
            bad += 1
            continue
        ip, dt_str, req, st_str, size_str, _, _ = m.groups()
        try:
            st = int(st_str)
        except ValueError:
            bad += 1
            continue
        if st < 100 or st > 599:
            bad += 1
            continue
        try:
            dt = _parse_dt(dt_str)
        except Exception:
            bad += 1
            continue
        parts = req.split()
        if len(parts) != 3:
            bad += 1
            continue
        method, path, proto = parts
        path = path.split("?", 1)[0]

        total += 1
        if 200 <= st <= 299:
            status["2xx"] += 1
        elif 300 <= st <= 399:
            status["3xx"] += 1
        elif 400 <= st <= 499:
            status["4xx"] += 1
        elif 500 <= st <= 599:
            status["5xx"] += 1

        path_counts[path] += 1
        ip_counts[ip] += 1
        try:
            size = int(size_str) if size_str != "-" else 0
        except ValueError:
            size = 0
        bytes_sum += size
        ip_times[ip].append((dt, path))

    top_paths = sorted(path_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    top_ips = sorted(ip_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]

    error_rate = round((status["4xx"] + status["5xx"]) / total, 4) if total else 0.0

    bursts = []
    for ip, entries in ip_times.items():
        entries.sort(key=lambda e: e[0])
        times = [e[0] for e in entries]
        n = len(times)
        intervals = []
        for k in range(n):
            j = k
            while j + 1 < n and (times[j + 1] - times[k]).total_seconds() <= window_seconds:
                j += 1
            if j - k + 1 >= threshold:
                intervals.append((k, j))

        merged = []
        for start, end in sorted(intervals, key=lambda x: x[0]):
            if merged and start <= merged[-1][1]:
                if end > merged[-1][1]:
                    merged[-1] = (merged[-1][0], end)
            else:
                merged.append((start, end))

        for a, b in merged:
            bursts.append({
                "ip": ip,
                "start": _fmt_dt(times[a]),
                "end": _fmt_dt(times[b]),
                "count": b - a + 1,
            })

    bursts.sort(key=lambda b: (b["start"], b["ip"]))

    return {
        "total": total,
        "bad_lines": bad,
        "status_classes": status,
        "top_paths": [[p, c] for p, c in top_paths],
        "top_ips": [[ip, c] for ip, c in top_ips],
        "bytes": bytes_sum,
        "error_rate": error_rate,
        "bursts": bursts,
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python3 logstats.py data/access.log [window_seconds] [threshold]")
    path = sys.argv[1]
    window = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    threshold = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    with open(path, encoding="utf-8", errors="replace") as f:
        result = analyze(f, window, threshold)
    print(json.dumps(result, ensure_ascii=False, indent=2))
