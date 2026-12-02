#!/usr/bin/env python3
"""Access log statistics and per-IP burst detection."""

import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone

LINE_RE = re.compile(
    r'^(\S+) \S+ \S+ \[([^\]]+)\] "([^"]*)" (\S+) (\S+)(?: .*)?$'
)
TIME_FORMAT = "%d/%b/%Y:%H:%M:%S %z"


def _parse_line(line: str):
    match = LINE_RE.match(line.rstrip("\n"))
    if not match:
        return None
    ip, time_text, request, status_text, size_text = match.groups()
    parts = request.split()
    if len(parts) != 3:
        return None
    _method, path, _protocol = parts
    if not status_text.isdigit():
        return None
    status = int(status_text)
    if status < 100 or status > 599:
        return None
    if size_text == "-":
        size = 0
    elif size_text.isdigit():
        size = int(size_text)
    else:
        return None
    try:
        dt = datetime.strptime(time_text, TIME_FORMAT)
    except ValueError:
        return None
    return ip, int(dt.timestamp()), path.split("?", 1)[0], status, size


def _format_utc(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _bursts_for_ip(ip: str, times: list, window_seconds: int, threshold: int) -> list:
    times.sort()
    n = len(times)
    intervals = []
    j = 0
    for k in range(n):
        if j < k:
            j = k
        while j + 1 < n and times[j + 1] - times[k] <= window_seconds:
            j += 1
        if j - k + 1 >= threshold:
            intervals.append([k, j])

    merged = []
    for start, end in intervals:
        if merged and start <= merged[-1][1]:
            if end > merged[-1][1]:
                merged[-1][1] = end
        else:
            merged.append([start, end])

    bursts = []
    for start, end in merged:
        bursts.append(
            {
                "ip": ip,
                "start": _format_utc(times[start]),
                "end": _format_utc(times[end]),
                "count": end - start + 1,
            }
        )
    return bursts


def analyze(lines, window_seconds: int = 60, threshold: int = 5) -> dict:
    total = 0
    bad_lines = 0
    status_classes = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
    paths = Counter()
    ips = Counter()
    ip_times = {}
    total_bytes = 0

    for line in lines:
        parsed = _parse_line(line)
        if parsed is None:
            bad_lines += 1
            continue
        ip, timestamp, path, status, size = parsed
        total += 1
        if 200 <= status <= 599:
            status_classes[f"{status // 100}xx"] += 1
        paths[path] += 1
        ips[ip] += 1
        ip_times.setdefault(ip, []).append(timestamp)
        total_bytes += size

    top_paths = [[value, count] for value, count in sorted(paths.items(), key=lambda item: (-item[1], item[0]))[:5]]
    top_ips = [[value, count] for value, count in sorted(ips.items(), key=lambda item: (-item[1], item[0]))[:5]]
    errors = status_classes["4xx"] + status_classes["5xx"]
    error_rate = round(errors / total, 4) if total else 0.0

    bursts = []
    for ip, times in ip_times.items():
        bursts.extend(_bursts_for_ip(ip, times, window_seconds, threshold))
    bursts.sort(key=lambda item: (item["start"], item["ip"]))

    return {
        "total": total,
        "bad_lines": bad_lines,
        "status_classes": status_classes,
        "top_paths": top_paths,
        "top_ips": top_ips,
        "bytes": total_bytes,
        "error_rate": error_rate,
        "bursts": bursts,
    }


def main() -> None:
    path = sys.argv[1]
    window = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    threshold = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    with open(path, encoding="utf-8") as f:
        result = analyze(f, window, threshold)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()