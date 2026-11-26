"""Task 06: access log statistics and request bursts (stdlib only, streaming)."""

import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone

LINE_RE = re.compile(
    r'^(\S+) \S+ \S+ \[([^\]]+)\] "([^"]*)" (\d+) (\d+|-)(?: .*)?$'
)
MONTHS = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
    "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
}
TIME_RE = re.compile(
    r"^(\d{2})/([A-Za-z]{3})/(\d{4}):(\d{2}):(\d{2}):(\d{2}) ([+-])(\d{2})(\d{2})$"
)


def _parse_time(s):
    m = TIME_RE.match(s)
    if not m:
        return None
    day, mon, year, hh, mm, ss, sign, oh, om = m.groups()
    if mon not in MONTHS:
        return None
    try:
        dt = datetime(
            int(year), MONTHS[mon], int(day),
            int(hh), int(mm), int(ss), tzinfo=timezone.utc,
        )
    except ValueError:
        return None
    offset = (int(oh) * 3600 + int(om) * 60) * (1 if sign == "+" else -1)
    return int(dt.timestamp()) - offset


def _top(counter, n=5):
    return [[k, v] for k, v in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:n]]


def analyze(lines, window_seconds: int = 60, threshold: int = 5) -> dict:
    total = 0
    bad_lines = 0
    classes = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
    paths = Counter()
    ips = Counter()
    ip_times = {}
    total_bytes = 0

    for line in lines:
        m = LINE_RE.match(line.rstrip("\r\n"))
        if not m:
            bad_lines += 1
            continue
        ip, timestr, request, status_s, size_s = m.groups()
        ts = _parse_time(timestr)
        if ts is None:
            bad_lines += 1
            continue
        parts = request.split()
        if len(parts) != 3:
            bad_lines += 1
            continue
        status = int(status_s)
        if not (100 <= status <= 599):
            bad_lines += 1
            continue
        path = parts[1].split("?", 1)[0]
        size = 0 if size_s == "-" else int(size_s)

        total += 1
        cls = f"{status // 100}xx"
        if cls in classes:
            classes[cls] += 1
        paths[path] += 1
        ips[ip] += 1
        ip_times.setdefault(ip, []).append(ts)
        total_bytes += size

    bursts = []
    for ip, times in ip_times.items():
        times.sort()
        n = len(times)
        j = 0
        a = b = None
        for k in range(n):
            if j < k:
                j = k
            while j + 1 < n and times[j + 1] - times[k] <= window_seconds:
                j += 1
            if j - k + 1 >= threshold:
                if a is None:
                    a, b = k, j
                elif k <= b:
                    b = max(b, j)
                else:
                    bursts.append((times[a], ip, times[b], b - a + 1))
                    a, b = k, j
        if a is not None:
            bursts.append((times[a], ip, times[b], b - a + 1))

    bursts.sort(key=lambda x: (x[0], x[1]))

    def fmt(ts):
        return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    errors = classes["4xx"] + classes["5xx"]
    error_rate = round(errors / total, 4) if total else 0.0

    return {
        "total": total,
        "bad_lines": bad_lines,
        "status_classes": classes,
        "top_paths": _top(paths),
        "top_ips": _top(ips),
        "bytes": total_bytes,
        "error_rate": error_rate,
        "bursts": [
            {"ip": ip, "start": fmt(start), "end": fmt(end), "count": count}
            for start, ip, end, count in bursts
        ],
    }


if __name__ == "__main__":
    window = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    threshold = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        result = analyze(f, window, threshold)
    print(json.dumps(result, ensure_ascii=False, indent=2))
