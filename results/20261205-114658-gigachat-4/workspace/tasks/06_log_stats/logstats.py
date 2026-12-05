#!/usr/bin/env python3
import json
import re
import sys
from collections import defaultdict
from datetime import datetime


_LINE_RE = re.compile(
    r'^(?P<ip>\S+) \S+ \S+ \[(?P<time>[^\]]+)\] "(?P<method>\S+) (?P<path>\S+) (?P<proto>\S+)" (?P<status>\S+) (?P<size>\S+)'
)


def _parse_time(s: str) -> int:
    dt = datetime.strptime(s, "%d/%b/%Y:%H:%M:%S %z")
    return int(dt.timestamp())


def _fmt_time(ts: int) -> str:
    return datetime.utcfromtimestamp(ts).strftime("%Y-%m-%dT%H:%M:%SZ")


def analyze(lines, window_seconds: int = 60, threshold: int = 5) -> dict:
    total = 0
    bad_lines = 0
    status_classes = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
    path_counts = defaultdict(int)
    ip_counts = defaultdict(int)
    bytes_sum = 0
    ip_times = defaultdict(list)

    for raw in lines:
        line = raw.rstrip("\n")
        m = _LINE_RE.match(line)
        if not m:
            bad_lines += 1
            continue
        try:
            status = int(m.group("status"))
        except ValueError:
            bad_lines += 1
            continue
        if status < 100 or status > 599:
            bad_lines += 1
            continue

        total += 1
        if 200 <= status <= 299:
            status_classes["2xx"] += 1
        elif 300 <= status <= 399:
            status_classes["3xx"] += 1
        elif 400 <= status <= 499:
            status_classes["4xx"] += 1
        elif 500 <= status <= 599:
            status_classes["5xx"] += 1

        path = m.group("path").split("?", 1)[0]
        path_counts[path] += 1
        ip = m.group("ip")
        ip_counts[ip] += 1

        size = m.group("size")
        if size == "-":
            size = 0
        else:
            try:
                size = int(size)
            except ValueError:
                size = 0
        bytes_sum += size

        try:
            ts = _parse_time(m.group("time"))
        except ValueError:
            bad_lines += 1
            continue
        ip_times[ip].append(ts)

    top_paths = sorted(path_counts.items(), key=lambda x: (-x[1], x[0]))[:5]
    top_ips = sorted(ip_counts.items(), key=lambda x: (-x[1], x[0]))[:5]

    error_rate = round((status_classes["4xx"] + status_classes["5xx"]) / total, 4) if total else 0.0

    bursts = []
    for ip, times in ip_times.items():
        if not times:
            continue
        times.sort()
        n = len(times)
        dense = []
        for k in range(n):
            j = k
            while j + 1 < n and times[j + 1] - times[k] <= window_seconds:
                j += 1
            if j - k + 1 >= threshold:
                dense.append((k, j))

        merged = []
        for seg in dense:
            if not merged:
                merged.append(list(seg))
            else:
                last = merged[-1]
                if seg[0] <= last[1]:
                    last[1] = max(last[1], seg[1])
                else:
                    merged.append(list(seg))

        for a, b in merged:
            bursts.append({
                "ip": ip,
                "start": _fmt_time(times[a]),
                "end": _fmt_time(times[b]),
                "count": b - a + 1,
            })

    bursts.sort(key=lambda b: (b["start"], b["ip"]))

    return {
        "total": total,
        "bad_lines": bad_lines,
        "status_classes": status_classes,
        "top_paths": top_paths,
        "top_ips": top_ips,
        "bytes": bytes_sum,
        "error_rate": error_rate,
        "bursts": bursts,
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: python3 logstats.py data/access.log [window_seconds] [threshold]", file=sys.stderr)
        sys.exit(1)
    path = sys.argv[1]
    window = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    threshold = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    with open(path, encoding="utf-8", errors="replace") as f:
        result = analyze(f, window, threshold)
    print(json.dumps(result, ensure_ascii=False, indent=2))
