import json
import re
import sys
from datetime import datetime, timedelta, timezone


LINE_RE = re.compile(
    r'^(\S+) \S+ \S+ \[(\d{2}/\w{3}/\d{4}:\d{2}:\d{2}:\d{2} [+-]\d{4})\] '
    r'"([A-Z]+) ([^"]*) HTTP/\d\.\d" ([1-5]\d\d) (-|\d+)(?:\s|$)'
)
STATUS_RE = re.compile(r'^(\d{3})$')
DATE_RE = re.compile(r'(\d{2})/(\w{3})/(\d{4}):(\d{2}):(\d{2}):(\d{2}) ([+-]\d{4})')


def parse_time(s):
    m = DATE_RE.search(s)
    if not m:
        return None
    dd, mon, yyyy, hh, mm, ss, off = m.groups()
    months = {n: i + 1 for i, n in enumerate(
        ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}
    tz = timezone(timedelta(hours=int(off[:3]), minutes=int(off[0] == "+" and 1 or -1) * int(off[3:]) // 100))
    dt = datetime(int(yyyy), months[mon], int(dd), int(hh), int(mm), int(ss), tzinfo=tz)
    return dt.astimezone(timezone.utc)


def analyze(lines, window_seconds=60, threshold=5):
    import os
    total = 0
    bad_lines = 0
    statuses = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
    ips = {}
    paths = {}
    bytes_total = 0
    err_count = 0
    times_by_ip = {}

    for raw in lines:
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", "replace")
        line = raw.rstrip("\n")
        m = LINE_RE.match(line)
        if not m:
            bad_lines += 1
            continue
        ip, tstr, method, req, status, bytess = m.groups()
        dt = parse_time(tstr)
        if dt is None:
            bad_lines += 1
            continue
        path = req.split("?")[0]
        total += 1
        if status.startswith("4") or status.startswith("5"):
            statuses["4xx" if status.startswith("4") else "5xx"] += 1
            err_count += 1
        if status.startswith("1"):
            pass
        else:
            statuses["%sxx" % status[0]] += 1
        if bytess == "-":
            b = 0
        else:
            b = int(bytess)
        bytes_total += b
        ips[ip] = ips.get(ip, 0) + 1
        times_by_ip.setdefault(ip, []).append(dt.timestamp())
        if path in paths:
            paths[path] += 1
        else:
            paths[path] = 1

    result = {
        "total": total,
        "bad_lines": bad_lines,
        "status_classes": statuses,
        "bytes": bytes_total,
        "error_rate": 0.0 if total == 0 else round(err_count / total, 4),
        "top_paths": sorted([list(p) for p in paths.items()], key=lambda x: (-x[1], x[0]))[:5],
        "top_ips": sorted([list(i) for i in ips.items()], key=lambda x: (-x[1], x[0]))[:5],
        "bursts": [],
    }
    result["top_paths"] = [p for p in result["top_paths"]]
    result["top_ips"] = [i for i in result["top_ips"]]

    for ip, ts in times_by_ip.items():
        ts = sorted(ts)
        n = len(ts)
        j = [0] * n
        r = 0
        for k in range(n):
            while r < n and ts[r] - ts[k] <= window_seconds:
                r += 1
            j[k] = r - 1
        merged = []
        k = 0
        while k < n:
            end = j[k]
            if end - k + 1 >= threshold:
                a, b = k, end
                changed = True
                while changed:
                    changed = False
                    for m in range(a, b + 1):
                        if j[m] > b:
                            b = j[m]
                            changed = True
                    for m in range(a, b + 1):
                        if j[m] < a:
                            a = j[m]
                            changed = True
                merged.append((a, b))
                k = b + 1
            else:
                k += 1
        for a, b in merged:
            start = datetime.fromtimestamp(ts[a], timezone.utc)
            end = datetime.fromtimestamp(ts[b], timezone.utc)
            result["bursts"].append({
                "ip": ip,
                "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "end": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "count": b - a + 1,
            })
    result["bursts"].sort(key=lambda b: (b["start"], b["ip"]))
    return result


def main():
    window = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    threshold = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    with open(sys.argv[1], encoding="utf-8") as f:
        res = analyze(f, window, threshold)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
