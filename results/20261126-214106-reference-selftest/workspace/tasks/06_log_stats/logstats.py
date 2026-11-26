import json
import re
import sys
from bisect import bisect_right
from datetime import datetime, timezone

LINE_RE = re.compile(
    r'^(\S+) \S+ \S+ \[(\d{2}/[A-Za-z]{3}/\d{4}:\d{2}:\d{2}:\d{2} [+-]\d{4})\] '
    r'"([^"]*)" (\S+) (\S+)(?: .*)?$'
)


def parse(line):
    m = LINE_RE.match(line.rstrip("\r\n"))
    if not m:
        return None
    ip, ts, req, status, size = m.groups()
    parts = req.split(" ")
    if len(parts) != 3 or not all(parts):
        return None
    if not status.isdigit():
        return None
    st = int(status)
    if st < 100 or st > 599:
        return None
    if size == "-":
        sz = 0
    elif size.isdigit():
        sz = int(size)
    else:
        return None
    try:
        t = datetime.strptime(ts, "%d/%b/%Y:%H:%M:%S %z")
    except ValueError:
        return None
    return ip, int(t.timestamp()), parts[1].split("?", 1)[0], st, sz


def top5(counter):
    return [[k, v] for k, v in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:5]]


def fmt_ts(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def bursts_for(ip, times, window, threshold):
    times.sort()
    n = len(times)
    out = []
    cur = None
    for k in range(n):
        j = bisect_right(times, times[k] + window) - 1
        if j - k + 1 >= threshold:
            if cur is not None and k <= cur[1]:
                cur[1] = max(cur[1], j)
            else:
                if cur is not None:
                    out.append(cur)
                cur = [k, j]
    if cur is not None:
        out.append(cur)
    return [{"ip": ip, "start": fmt_ts(times[a]), "end": fmt_ts(times[b]), "count": b - a + 1}
            for a, b in out]


def analyze(lines, window_seconds=60, threshold=5):
    total = bad = nbytes = errors = 0
    classes = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
    paths, ips, times = {}, {}, {}
    for line in lines:
        r = parse(line)
        if r is None:
            bad += 1
            continue
        ip, t, path, st, sz = r
        total += 1
        nbytes += sz
        c = st // 100
        if c >= 2:
            classes[f"{c}xx"] += 1
        if c in (4, 5):
            errors += 1
        paths[path] = paths.get(path, 0) + 1
        ips[ip] = ips.get(ip, 0) + 1
        times.setdefault(ip, []).append(t)
    bursts = []
    for ip, ts in times.items():
        bursts += bursts_for(ip, ts, window_seconds, threshold)
    bursts.sort(key=lambda b: (b["start"], b["ip"]))
    return {
        "total": total,
        "bad_lines": bad,
        "status_classes": classes,
        "top_paths": top5(paths),
        "top_ips": top5(ips),
        "bytes": nbytes,
        "error_rate": round(errors / total, 4) if total else 0.0,
        "bursts": bursts,
    }


if __name__ == "__main__":
    w = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    th = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    with open(sys.argv[1], encoding="utf-8", errors="replace") as f:
        print(json.dumps(analyze(f, w, th), ensure_ascii=False, indent=2))
