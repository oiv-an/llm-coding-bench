import json
import re
import sys
from datetime import datetime, timezone
from heapq import nlargest


LINE_RE = re.compile(
    r'^(\S+) \S+ \S+ \[([^\]]+)\] "([^"]*)" (\d+) (\S+) "([^"]*)" "([^"]*)"\s*$'
)

MONTHS = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
    "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
}

TIME_RE = re.compile(r"^(\d{1,2})/([A-Za-z]{3})/(\d{4}):(\d{2}):(\d{2}):(\d{2}) ([+-])(\d{2})(\d{2})$")


def _parse_time(value: str):
    m = TIME_RE.match(value.strip())
    if not m:
        return None
    day, mon_s, year, hh, mm, ss, sign, oh, om = m.groups()
    mon = MONTHS.get(mon_s)
    if mon is None:
        return None
    try:
        offset_min = int(oh) * 60 + int(om)
        if sign == "-":
            offset_min = -offset_min
        from datetime import timedelta
        tz = timezone(timedelta(minutes=offset_min))
        dt = datetime(int(year), mon, int(day), int(hh), int(mm), int(ss), tzinfo=tz)
    except ValueError:
        return None
    return int(dt.astimezone(timezone.utc).timestamp())


def _top(counter, limit=5):
    items = list(counter.items())
    items.sort(key=lambda kv: (-kv[1], kv[0]))
    return [[k, v] for k, v in items[:limit]]


def analyze(lines, window_seconds: int = 60, threshold: int = 5) -> dict:
    total = 0
    bad_lines = 0
    status_classes = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
    path_counts = {}
    ip_counts = {}
    bytes_total = 0
    error_count = 0
    ip_times = {}

    for raw in lines:
        line = raw.rstrip("\r\n")
        if not line.strip():
            bad_lines += 1
            continue
        m = LINE_RE.match(line)
        if not m:
            bad_lines += 1
            continue
        ip, time_s, request, status_s, size_s, _ref, _ua = m.groups()
        ts = _parse_time(time_s)
        if ts is None:
            bad_lines += 1
            continue
        parts = request.split()
        if len(parts) != 3:
            bad_lines += 1
            continue
        try:
            status = int(status_s)
        except ValueError:
            bad_lines += 1
            continue
        if status < 100 or status > 599:
            bad_lines += 1
            continue
        if size_s == "-":
            size = 0
        else:
            try:
                size = int(size_s)
            except ValueError:
                bad_lines += 1
                continue
            if size < 0:
                bad_lines += 1
                continue

        total += 1
        cls = status // 100
        if cls in (2, 3, 4, 5):
            status_classes[f"{cls}xx"] += 1
        if cls in (4, 5):
            error_count += 1
        path = parts[1].split("?", 1)[0]
        path_counts[path] = path_counts.get(path, 0) + 1
        ip_counts[ip] = ip_counts.get(ip, 0) + 1
        bytes_total += size
        ip_times.setdefault(ip, []).append(ts)

    error_rate = round(error_count / total, 4) if total else 0.0

    bursts = []
    for ip, times in ip_times.items():
        times.sort()
        n = len(times)
        if n < threshold:
            continue
        # two-pointer to find j(k)
        j = -1
        intervals = []
        for k in range(n):
            if j < k - 1:
                j = k - 1
            while j + 1 < n and times[j + 1] - times[k] <= window_seconds:
                j += 1
            if j - k + 1 >= threshold:
                intervals.append((k, j))
        merged = []
        for a, b in intervals:
            if merged and a <= merged[-1][1]:
                if b > merged[-1][1]:
                    merged[-1][1] = b
            else:
                merged.append([a, b])
        for a, b in merged:
            bursts.append({
                "ip": ip,
                "start": datetime.fromtimestamp(times[a], tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "end": datetime.fromtimestamp(times[b], tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "count": b - a + 1,
            })

    bursts.sort(key=lambda x: (x["start"], x["ip"]))

    return {
        "total": total,
        "bad_lines": bad_lines,
        "status_classes": status_classes,
        "top_paths": _top(path_counts),
        "top_ips": _top(ip_counts),
        "bytes": bytes_total,
        "error_rate": error_rate,
        "bursts": bursts,
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 logstats.py access.log [window_seconds] [threshold]", file=sys.stderr)
        sys.exit(1)
    path = sys.argv[1]
    window = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    threshold = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        result = analyze(f, window, threshold)
    print(json.dumps(result, ensure_ascii=False, indent=2))
