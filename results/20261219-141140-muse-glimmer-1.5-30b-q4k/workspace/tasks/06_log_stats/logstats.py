import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone

LOG_RE = re.compile(
    r'^(\S+) \S+ \S+ \[([^\]]+)\] "([^"]*)" (\S+) (\S+)'
)
MONTHS = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
    "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
}


def _parse_time(s):
    # 10/Mar/2026:13:55:36 +0300
    m = re.match(r"^(\d{2})/([A-Za-z]{3})/(\d{4}):(\d{2}):(\d{2}):(\d{2}) ([+-])(\d{2})(\d{2})$", s.strip())
    if not m:
        return None
    day, mon, year, hh, mm, ss, sign, off_h, off_m = m.groups()
    if mon not in MONTHS:
        return None
    from datetime import timedelta
    offset = timedelta(hours=int(off_h), minutes=int(off_m))
    if sign == "-":
        offset = -offset
    try:
        dt = datetime(int(year), MONTHS[mon], int(day), int(hh), int(mm), int(ss),
                      tzinfo=timezone(offset))
    except ValueError:
        return None
    return dt.timestamp()


def _fmt_utc(ts):
    dt = datetime.fromtimestamp(ts, tz=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def analyze(lines, window_seconds: int = 60, threshold: int = 5) -> dict:
    total = 0
    bad = 0
    status_classes = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
    path_counts = Counter()
    ip_counts = Counter()
    total_bytes = 0
    ip_times = {}  # ip -> list of timestamps

    for raw in lines:
        line = raw.rstrip("\n").rstrip("\r")
        if not line.strip():
            bad += 1
            continue
        m = LOG_RE.match(line)
        if not m:
            bad += 1
            continue
        ip, time_str, request, status_s, size_s = m.groups()
        if status_s == "-":
            bad += 1
            continue
        try:
            status = int(status_s)
        except ValueError:
            bad += 1
            continue
        if not (100 <= status <= 599):
            bad += 1
            continue
        if size_s == "-":
            size = 0
        else:
            try:
                size = int(size_s)
            except ValueError:
                bad += 1
                continue
            if size < 0:
                bad += 1
                continue
        parts = request.split()
        if len(parts) != 3:
            bad += 1
            continue
        _method, path_full, _proto = parts
        if not path_full:
            bad += 1
            continue
        ts = _parse_time(time_str)
        if ts is None:
            bad += 1
            continue
        path = path_full.split("?", 1)[0]
        total += 1
        if status >= 200:
            status_classes[f"{status // 100}xx"] += 1
        path_counts[path] += 1
        ip_counts[ip] += 1
        total_bytes += size
        ip_times.setdefault(ip, []).append(ts)

    def top(counter):
        return [[k, v] for k, v in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:5]]

    error_rate = round((status_classes["4xx"] + status_classes["5xx"]) / total, 4) if total else 0.0

    bursts = []
    for ip, times in ip_times.items():
        times.sort()
        n = len(times)
        j = 0
        intervals = []
        for k in range(n):
            if j < k:
                j = k
            while j + 1 < n and times[j + 1] - times[k] <= window_seconds:
                j += 1
            if j - k + 1 >= threshold:
                intervals.append((k, j))
        if not intervals:
            continue
        # Merge overlapping intervals (shared index)
        a, b = intervals[0]
        for ka, kb in intervals[1:]:
            if ka <= b:  # shares index (ka <= previous b)
                if kb > b:
                    b = kb
            else:
                bursts.append({"ip": ip, "start": _fmt_utc(times[a]), "end": _fmt_utc(times[b]), "count": b - a + 1})
                a, b = ka, kb
        bursts.append({"ip": ip, "start": _fmt_utc(times[a]), "end": _fmt_utc(times[b]), "count": b - a + 1})

    bursts.sort(key=lambda b: (b["start"], b["ip"]))
    return {
        "total": total,
        "bad_lines": bad,
        "status_classes": status_classes,
        "top_paths": top(path_counts),
        "top_ips": top(ip_counts),
        "bytes": total_bytes,
        "error_rate": error_rate,
        "bursts": bursts,
    }


def main(argv):
    if len(argv) < 1:
        print("Usage: logstats.py <file> [window_seconds] [threshold]", file=sys.stderr)
        sys.exit(1)
    window = int(argv[1]) if len(argv) > 1 else 60
    threshold = int(argv[2]) if len(argv) > 2 else 5
    with open(argv[0], encoding="utf-8", errors="replace") as f:
        result = analyze(f, window, threshold)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
