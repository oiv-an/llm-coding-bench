import re
import json
import sys
from datetime import datetime, timezone
from collections import defaultdict, Counter

MONTHS = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
    "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
}

TIME_RE = re.compile(r"^(\d{2})/([A-Za-z]{3})/(\d{4}):(\d{2}):(\d{2}):(\d{2}) ([+-])(\d{2})(\d{2})$")


def _parse_time(s):
    m = TIME_RE.match(s)
    if not m:
        return None
    day, mon, year, hh, mm, ss, sign, oh, om = m.groups()
    month = MONTHS.get(mon)
    if month is None:
        return None
    try:
        offset = (int(oh) * 60 + int(om)) * (1 if sign == "+" else -1)
        dt = datetime(int(year), month, int(day), int(hh), int(mm), int(ss),
                      tzinfo=timezone.utc)
    except ValueError:
        return None
    # manual offset handling (avoid timedelta micro steps)
    from datetime import timedelta
    return dt - timedelta(minutes=offset)


def _parse_line(line):
    """Return dict or None for a malformed line."""
    if line.endswith("\n"):
        line = line[:-1]
    if line.endswith("\r"):
        line = line[:-1]
    if not line.strip():
        return None

    try:
        ip, rest = line.split(" ", 1)
    except ValueError:
        return None
    # rest: "- - [time] "req" status size "ref" "ua""
    if not rest.startswith("- - ["):
        # could be ident/user variations; require exactly "- - "
        pass
    parts = rest.split(" ", 2)
    if len(parts) < 3:
        return None
    ident, userid, remainder = parts
    if not remainder.startswith("["):
        return None
    close = remainder.find("] ")
    if close < 0:
        return None
    time_str = remainder[1:close]
    tail = remainder[close + 2:]

    # request in quotes
    if not tail.startswith('"'):
        return None
    req_end = tail.find('" ', 1)
    if req_end < 0:
        return None
    request = tail[1:req_end]
    tail = tail[req_end + 2:]

    fields = tail.split(" ")
    if len(fields) < 2:
        return None
    status_str, size_str = fields[0], fields[1]

    if not status_str.isdigit() or len(status_str) != 3:
        return None
    status = int(status_str)
    if status < 100 or status > 599:
        return None

    if size_str == "-":
        size = 0
    else:
        if not size_str.isdigit():
            return None
        size = int(size_str)

    req_parts = request.split(" ")
    if len(req_parts) != 3:
        return None
    method, path_raw, proto = req_parts
    if not method or not path_raw or not proto:
        return None
    path = path_raw.split("?", 1)[0]

    dt = _parse_time(time_str)
    if dt is None:
        return None

    return {"ip": ip, "dt": dt, "status": status, "path": path, "size": size}


def analyze(lines, window_seconds=60, threshold=5):
    total = 0
    bad = 0
    status_classes = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
    paths = Counter()
    ips = Counter()
    total_bytes = 0
    ip_times = defaultdict(list)

    for raw in lines:
        rec = _parse_line(raw)
        if rec is None:
            bad += 1
            continue
        total += 1
        cls = rec["status"] // 100
        key = f"{cls}xx"
        if key in status_classes:
            status_classes[key] += 1
        paths[rec["path"]] += 1
        ips[rec["ip"]] += 1
        total_bytes += rec["size"]
        ip_times[rec["ip"]].append(rec["dt"].timestamp())

    bursts = []
    for ip, times in ip_times.items():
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
                intervals.append((k, j))
        merged = []
        for a, b in intervals:
            if merged and a <= merged[-1][1]:
                if b > merged[-1][1]:
                    merged[-1] = (merged[-1][0], b)
            else:
                merged.append((a, b))
        for a, b in merged:
            bursts.append({
                "ip": ip,
                "start": _fmt_utc(times[a]),
                "end": _fmt_utc(times[b]),
                "count": b - a + 1,
            })

    bursts.sort(key=lambda x: (x["start"], x["ip"]))

    top_paths = [list(x) for x in sorted(paths.items(), key=lambda kv: (-kv[1], kv[0]))[:5]]
    top_ips = [list(x) for x in sorted(ips.items(), key=lambda kv: (-kv[1], kv[0]))[:5]]

    error_rate = 0.0
    if total:
        error_rate = round((status_classes["4xx"] + status_classes["5xx"]) / total, 4)

    return {
        "total": total,
        "bad_lines": bad,
        "status_classes": status_classes,
        "top_paths": top_paths,
        "top_ips": top_ips,
        "bytes": total_bytes,
        "error_rate": error_rate,
        "bursts": bursts,
    }


def _fmt_utc(ts):
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main():
    if len(sys.argv) < 2:
        print("usage: logstats.py FILE [window_seconds] [threshold]", file=sys.stderr)
        sys.exit(2)
    path = sys.argv[1]
    window = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    threshold = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    with open(path, encoding="utf-8", errors="replace") as f:
        result = analyze(f, window, threshold)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
