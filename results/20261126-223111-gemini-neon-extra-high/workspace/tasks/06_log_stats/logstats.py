from __future__ import annotations

import array
import json
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Iterable

_LINE_RE = re.compile(
    r'^(?P<ip>\S+) \S+ \S+ \[(?P<time>[^\]]+)\] '
    r'"(?P<req>(?:[^"\\]|\\.)*)" '
    r'(?P<status>\d+) (?P<size>\d+|-) '
    r'"(?:[^"\\]|\\.)*" "(?:[^"\\]|\\.)*"$'
)

_TIME_RE = re.compile(
    r'^(\d{2})/([A-Za-z]{3})/(\d{4}):(\d{2}):(\d{2}):(\d{2}) ([+-])(\d{2})(\d{2})$'
)

_MONTHS = {
    "Jan": 1,
    "Feb": 2,
    "Mar": 3,
    "Apr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Aug": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dec": 12,
}

_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_ONE_SEC = timedelta(seconds=1)


def _parse_timestamp(raw: str) -> int | None:
    m = _TIME_RE.match(raw)
    if not m:
        return None
    day = int(m.group(1))
    month = _MONTHS.get(m.group(2))
    if month is None:
        return None
    year = int(m.group(3))
    hour = int(m.group(4))
    minute = int(m.group(5))
    second = int(m.group(6))
    sign = 1 if m.group(7) == "+" else -1
    tz_hours = int(m.group(8))
    tz_minutes = int(m.group(9))
    if tz_hours >= 24 or tz_minutes >= 60:
        return None
    tz = timezone(timedelta(minutes=sign * (tz_hours * 60 + tz_minutes)))
    try:
        dt = datetime(year, month, day, hour, minute, second, tzinfo=tz)
    except ValueError:
        return None
    return (dt - _EPOCH) // _ONE_SEC


def _format_utc(ts: int) -> str:
    dt = _EPOCH + timedelta(seconds=ts)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _find_bursts(
    ip: str,
    timestamps: array.array,
    window_seconds: int,
    threshold: int,
) -> list[dict]:
    n = len(timestamps)
    if n == 0 or threshold <= 0 or n < threshold:
        return []
    ts_sorted = sorted(timestamps)
    bursts: list[dict] = []
    cur_a = -1
    cur_b = -1
    j = 0
    for k in range(n):
        if j < k:
            j = k
        limit = ts_sorted[k] + window_seconds
        while j + 1 < n and ts_sorted[j + 1] <= limit:
            j += 1
        if j - k + 1 >= threshold:
            if cur_a == -1:
                cur_a, cur_b = k, j
            elif k <= cur_b:
                if j > cur_b:
                    cur_b = j
            else:
                bursts.append(
                    {
                        "ip": ip,
                        "start": _format_utc(ts_sorted[cur_a]),
                        "end": _format_utc(ts_sorted[cur_b]),
                        "count": cur_b - cur_a + 1,
                    }
                )
                cur_a, cur_b = k, j
    if cur_a != -1:
        bursts.append(
            {
                "ip": ip,
                "start": _format_utc(ts_sorted[cur_a]),
                "end": _format_utc(ts_sorted[cur_b]),
                "count": cur_b - cur_a + 1,
            }
        )
    return bursts


def analyze(
    lines: Iterable[str],
    window_seconds: int = 60,
    threshold: int = 5,
) -> dict:
    total = 0
    bad_lines = 0
    total_bytes = 0
    status_classes = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
    path_counts: Counter[str] = Counter()
    ip_counts: Counter[str] = Counter()
    ip_times: dict[str, array.array] = {}

    for raw_line in lines:
        line = raw_line.rstrip("\r\n")
        m = _LINE_RE.match(line)
        if not m:
            bad_lines += 1
            continue

        req_parts = m.group("req").split(" ")
        if len(req_parts) != 3 or not all(req_parts):
            bad_lines += 1
            continue

        status = int(m.group("status"))
        if status < 100 or status > 599:
            bad_lines += 1
            continue

        ts = _parse_timestamp(m.group("time"))
        if ts is None:
            bad_lines += 1
            continue

        size_raw = m.group("size")
        size = 0 if size_raw == "-" else int(size_raw)

        ip = m.group("ip")
        path = req_parts[1].split("?", 1)[0]

        total += 1
        total_bytes += size
        if 200 <= status <= 299:
            status_classes["2xx"] += 1
        elif 300 <= status <= 399:
            status_classes["3xx"] += 1
        elif 400 <= status <= 499:
            status_classes["4xx"] += 1
        elif 500 <= status <= 599:
            status_classes["5xx"] += 1

        path_counts[path] += 1
        ip_counts[ip] += 1
        arr = ip_times.get(ip)
        if arr is None:
            arr = array.array("q")
            ip_times[ip] = arr
        arr.append(ts)

    top_paths = [
        [p, c]
        for p, c in sorted(path_counts.items(), key=lambda x: (-x[1], x[0]))[:5]
    ]
    top_ips = [
        [ip, c]
        for ip, c in sorted(ip_counts.items(), key=lambda x: (-x[1], x[0]))[:5]
    ]

    error_rate = (
        round((status_classes["4xx"] + status_classes["5xx"]) / total, 4)
        if total > 0
        else 0.0
    )

    bursts: list[dict] = []
    for ip, arr in ip_times.items():
        bursts.extend(_find_bursts(ip, arr, window_seconds, threshold))
    bursts.sort(key=lambda b: (b["start"], b["ip"]))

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


def main(argv: list[str]) -> int:
    if len(argv) < 2 or len(argv) > 4:
        print(
            "Usage: python3 logstats.py access.log [window_seconds] [threshold]",
            file=sys.stderr,
        )
        return 1
    path = argv[1]
    window_seconds = int(argv[2]) if len(argv) >= 3 else 60
    threshold = int(argv[3]) if len(argv) >= 4 else 5
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        result = analyze(f, window_seconds=window_seconds, threshold=threshold)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
