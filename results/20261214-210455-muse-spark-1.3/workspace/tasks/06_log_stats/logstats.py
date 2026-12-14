"""Task 06: access log stats and burst detection.

analyze(lines, window_seconds=60, threshold=5) -> dict
CLI: python3 logstats.py data/access.log [window_seconds] [threshold]

Memory-friendly: does not retain all lines; only aggregates counters and,
per IP, a list of request timestamps (needed for burst detection).
"""

import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone

MONTHS = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
    "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
}

# ip, [time], "method path protocol", status, size
LOG_PATTERN = re.compile(
    r'^(\S+) \S+ \S+ \[([^\]]+)\] "(\S+) (\S+) (\S+)" (\S+) (\S+)'
)


def _parse_time(s):
    """Parse '10/Mar/2026:13:55:36 +0300' -> UTC datetime or None."""
    s = s.strip()
    if " " not in s:
        return None
    main, tz = s.rsplit(" ", 1)
    if ":" not in main:
        return None
    datepart, timepart = main.split(":", 1)
    try:
        day_s, mon_s, year_s = datepart.split("/")
        day = int(day_s)
        month = MONTHS[mon_s]
        year = int(year_s)
        hh, mm, ss = (int(x) for x in timepart.split(":"))
    except Exception:
        return None
    tzs = tz.strip()
    if len(tzs) not in (5, 6):
        return None
    sign = tzs[0]
    if sign not in "+-":
        return None
    digits = tzs[1:].replace(":", "")
    if not digits.isdigit() or len(digits) != 4:
        return None
    off_h = int(digits[:2])
    off_m = int(digits[2:])
    offset_seconds = (off_h * 3600 + off_m * 60) * (1 if sign == "+" else -1)
    try:
        naive = datetime(year, month, day, hh, mm, ss)
    except ValueError:
        return None
    from datetime import timedelta
    return (naive - timedelta(seconds=offset_seconds)).replace(tzinfo=timezone.utc)


def _strip_qs(path):
    return path.split("?", 1)[0] if "?" in path else path


def analyze(lines, window_seconds=60, threshold=5):
    total = 0
    bad_lines = 0
    classes = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
    path_counts = defaultdict(int)
    ip_counts = defaultdict(int)
    bytes_total = 0
    ip_times = defaultdict(list)

    for raw in lines:
        line = (raw if isinstance(raw, str) else "").rstrip("\n")
        stripped = line.strip()
        if not stripped:
            bad_lines += 1
            continue
        m = LOG_PATTERN.match(stripped)
        if not m:
            bad_lines += 1
            continue
        ip, time_str, method, path_raw, protocol, status, size = m.groups()

        status_int = int(status) if status.isdigit() and len(status) == 3 else -1
        if status_int < 100 or status_int > 599:
            bad_lines += 1
            continue

        dt = _parse_time(time_str)
        if dt is None:
            bad_lines += 1
            continue

        # bytes
        if size == "-":
            size_val = 0
        elif size.isdigit():
            size_val = int(size)
        else:
            bad_lines += 1
            continue

        total += 1
        bytes_total += size_val

        sc = status_int // 100
        if sc == 2:
            classes["2xx"] += 1
        elif sc == 3:
            classes["3xx"] += 1
        elif sc == 4:
            classes["4xx"] += 1
        elif sc == 5:
            classes["5xx"] += 1
        # 1xx: counted in total but not in classes

        path = _strip_qs(path_raw)
        path_counts[path] += 1
        ip_counts[ip] += 1
        ip_times[ip].append(dt.timestamp())

    error_count = classes["4xx"] + classes["5xx"]
    error_rate = round(error_count / total, 4) if total else 0.0

    bursts = []
    for ip, times in ip_times.items():
        times.sort()
        n = len(times)
        intervals = []
        for k in range(n):
            # largest j with times[j]-times[k] <= window
            limit = times[k] + window_seconds
            lo, hi = k, n - 1
            j = k - 1
            while lo <= hi:
                mid = (lo + hi) // 2
                if times[mid] <= limit:
                    j = mid
                    lo = mid + 1
                else:
                    hi = mid - 1
            if j - k + 1 >= threshold:
                intervals.append([k, j])
        # merge intervals sharing at least one index (k2 <= end1)
        intervals.sort()
        merged = []
        for k, j in intervals:
            if merged and k <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], j)
            else:
                merged.append([k, j])
        for a, b in merged:
            start = datetime.fromtimestamp(times[a], tz=timezone.utc)
            end = datetime.fromtimestamp(times[b], tz=timezone.utc)
            bursts.append({
                "ip": ip,
                "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "end": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "count": b - a + 1,
                "_start_ts": times[a],
            })

    bursts.sort(key=lambda x: (x["_start_ts"], x["ip"]))
    for b in bursts:
        del b["_start_ts"]

    top_paths = sorted(path_counts.items(), key=lambda x: (-x[1], x[0]))[:5]
    top_ips = sorted(ip_counts.items(), key=lambda x: (-x[1], x[0]))[:5]

    return {
        "total": total,
        "bad_lines": bad_lines,
        "status_classes": classes,
        "top_paths": [[p, c] for p, c in top_paths],
        "top_ips": [[ip, c] for ip, c in top_ips],
        "bytes": bytes_total,
        "error_rate": error_rate,
        "bursts": bursts,
    }


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "data/access.log"
    ws = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    th = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    with open(path, encoding="utf-8") as f:
        result = analyze(f, ws, th)
    print(json.dumps(result, ensure_ascii=False, indent=2))
