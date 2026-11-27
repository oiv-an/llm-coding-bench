#!/usr/bin/env python3
"""Streaming combined access-log statistics and burst detection."""

import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from urllib.parse import urlsplit

LOG_RE = re.compile(r'^(\S+) \S+ \S+ \[([^]]+)\] "([^"]*)" (\S+) (\S+)(?: .*)?$')
TIME_FORMAT = "%d/%b/%Y:%H:%M:%S %z"


def analyze(lines, window_seconds: int = 60, threshold: int = 5) -> dict:
    total = 0
    bad_lines = 0
    status_classes = {f"{n}xx": 0 for n in range(2, 6)}
    paths = Counter()
    ips = Counter()
    bytes_total = 0
    times = defaultdict(list)

    for raw in lines:
        line = raw.rstrip("\r\n")
        match = LOG_RE.fullmatch(line)
        if not match:
            bad_lines += 1
            continue
        ip, time_text, request, status_text, size_text = match.groups()
        parts = request.split()
        if len(parts) != 3:
            bad_lines += 1
            continue
        try:
            status = int(status_text)
            timestamp = datetime.strptime(time_text, TIME_FORMAT)
            size = 0 if size_text == "-" else int(size_text)
            if not 100 <= status <= 599 or size < 0:
                raise ValueError
        except (ValueError, OverflowError):
            bad_lines += 1
            continue
        total += 1
        if 200 <= status <= 599:
            status_classes[f"{status // 100}xx"] += 1
        path = urlsplit(parts[1]).path or "/"
        paths[path] += 1
        ips[ip] += 1
        bytes_total += size
        times[ip].append(timestamp.timestamp())

    bursts = []
    for ip, values in times.items():
        values.sort()
        n = len(values)
        right = 0
        run_start = None
        active_end = -1
        for left in range(n):
            right = max(right, left)
            while right < n and values[right] - values[left] <= window_seconds:
                right += 1
            end = right - 1
            if end - left + 1 >= threshold:
                if run_start is None:
                    run_start, active_end = left, end
                elif left <= active_end:
                    active_end = max(active_end, end)
                else:
                    bursts.append(_burst(ip, values, run_start, active_end))
                    run_start, active_end = left, end
            elif run_start is not None and left > active_end:
                bursts.append(_burst(ip, values, run_start, active_end))
                run_start, active_end = None, -1
        if run_start is not None:
            bursts.append(_burst(ip, values, run_start, active_end))

    bursts.sort(key=lambda item: (item["start"], item["ip"]))
    error_count = status_classes["4xx"] + status_classes["5xx"]
    return {
        "total": total,
        "bad_lines": bad_lines,
        "status_classes": status_classes,
        "top_paths": [[key, count] for key, count in sorted(paths.items(), key=lambda item: (-item[1], item[0]))[:5]],
        "top_ips": [[key, count] for key, count in sorted(ips.items(), key=lambda item: (-item[1], item[0]))[:5]],
        "bytes": bytes_total,
        "error_rate": round(error_count / total, 4) if total else 0.0,
        "bursts": bursts,
    }


def _burst(ip, values, start, end):
    def utc_string(epoch):
        return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"ip": ip, "start": utc_string(values[start]), "end": utc_string(values[end]), "count": end - start + 1}


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3, 4):
        raise SystemExit("Usage: python3 logstats.py data/access.log [window_seconds] [threshold]")
    window = int(sys.argv[2]) if len(sys.argv) >= 3 else 60
    threshold = int(sys.argv[3]) if len(sys.argv) >= 4 else 5
    with open(sys.argv[1], encoding="utf-8") as f:
        result = analyze(f, window, threshold)
    print(json.dumps(result, ensure_ascii=False, indent=2))
