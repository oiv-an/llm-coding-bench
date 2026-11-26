import json
import re
import sys
from collections import defaultdict, Counter
from datetime import datetime, timezone, timedelta

LINE_RE = re.compile(
    r'^(\S+) \S+ \S+ \[([^\]]+)\] "([^"]*)" (\S+) (\S+)(?: .*)?$'
)

MONTHS = {"Jan":1,"Feb":2,"Mar":3,"Apr":4,"May":5,"Jun":6,"Jul":7,"Aug":8,"Sep":9,"Oct":10,"Nov":11,"Dec":12}


def _parse_time(s):
    # 10/Mar/2026:13:55:36 +0300
    m = re.match(r'(\d{2})/(\w{3})/(\d{4}):(\d{2}):(\d{2}):(\d{2}) ([+-]\d{4})', s)
    if not m:
        return None
    dd, mon, yyyy, hh, mm, ss, tz = m.groups()
    if mon not in MONTHS:
        return None
    try:
        dt = datetime(int(yyyy), MONTHS[mon], int(dd), int(hh), int(mm), int(ss))
    except ValueError:
        return None
    sign = tz[0]
    oh = int(tz[1:3]); om = int(tz[3:5])
    offset = timedelta(hours=oh, minutes=om)
    if sign == '-':
        offset = -offset
    dt = dt.replace(tzinfo=timezone(offset))
    return dt.astimezone(timezone.utc)


def analyze(lines, window_seconds=60, threshold=5):
    total = 0
    bad = 0
    status_classes = {"2xx":0,"3xx":0,"4xx":0,"5xx":0}
    path_counter = Counter()
    ip_counter = Counter()
    bytes_total = 0
    ip_times = defaultdict(list)

    for raw in lines:
        line = raw.rstrip("\n").rstrip("\r")
        if line.strip() == "":
            bad += 1
            continue
        m = LINE_RE.match(line)
        if not m:
            bad += 1
            continue
        ip, timestr, request, status_str, size_str = m.groups()
        # parse request
        parts = request.split()
        if len(parts) != 3:
            bad += 1
            continue
        method, path, proto = parts
        # status numeric
        if not status_str.isdigit():
            bad += 1
            continue
        status = int(status_str)
        if status < 100 or status > 599:
            bad += 1
            continue
        # parse time
        dt = _parse_time(timestr)
        if dt is None:
            bad += 1
            continue
        # size
        if size_str == "-":
            size = 0
        else:
            if not size_str.isdigit():
                bad += 1
                continue
            size = int(size_str)
        # path strip query
        path = path.split("?")[0]
        total += 1
        if 200 <= status <= 299:
            status_classes["2xx"] += 1
        elif 300 <= status <= 399:
            status_classes["3xx"] += 1
        elif 400 <= status <= 499:
            status_classes["4xx"] += 1
        elif 500 <= status <= 599:
            status_classes["5xx"] += 1
        path_counter[path] += 1
        ip_counter[ip] += 1
        bytes_total += size
        ip_times[ip].append(dt)

    def top_n(counter):
        items = sorted(counter.items(), key=lambda x: (-x[1], x[0]))
        return [list(x) for x in items[:5]]

    top_paths = top_n(path_counter)
    top_ips = top_n(ip_counter)

    error_rate = round((status_classes["4xx"] + status_classes["5xx"]) / total, 4) if total else 0.0

    # bursts
    bursts = []
    for ip, times in ip_times.items():
        times_sorted = sorted(times)
        n = len(times_sorted)
        # compute intervals [k, j(k)] dense
        intervals = []
        for k in range(n):
            # j largest with times[j]-times[k] <= window
            # binary-ish linear
            j = k
            while j + 1 < n and (times_sorted[j+1] - times_sorted[k]).total_seconds() <= window_seconds:
                j += 1
            if j - k + 1 >= threshold:
                intervals.append((k, j))
        # merge overlapping index intervals (transitive)
        if not intervals:
            continue
        intervals.sort()
        merged = [intervals[0]]
        for a, b in intervals[1:]:
            last_a, last_b = merged[-1]
            if a <= last_b:  # share index
                merged[-1] = (last_a, max(last_b, b))
            else:
                merged.append((a, b))
        for a, b in merged:
            start = times_sorted[a].astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            end = times_sorted[b].astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            bursts.append({"ip": ip, "start": start, "end": end, "count": b - a + 1})

    bursts.sort(key=lambda x: (x["start"], x["ip"]))

    result = {
        "total": total,
        "bad_lines": bad,
        "status_classes": status_classes,
        "top_paths": top_paths,
        "top_ips": top_ips,
        "bytes": bytes_total,
        "error_rate": error_rate,
        "bursts": bursts,
    }
    return result


if __name__ == "__main__":
    if len(sys.argv) >= 2:
        ws = int(sys.argv[2]) if len(sys.argv) > 2 else 60
        th = int(sys.argv[3]) if len(sys.argv) > 3 else 5
        with open(sys.argv[1], encoding="utf-8") as f:
            res = analyze(f, ws, th)
        print(json.dumps(res, ensure_ascii=False, indent=2))