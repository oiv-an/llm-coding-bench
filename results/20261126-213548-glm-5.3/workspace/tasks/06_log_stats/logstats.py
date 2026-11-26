import json
import re
import sys
from collections import Counter, defaultdict, deque
from datetime import datetime, timezone


LINE_RE = re.compile(
    r'^(\S+) \S+ \S+ \[([^\]]+)\] "([^"]*)" (\d+) (\S+)$'
)


def _parse_time(s):
    # e.g. 10/Mar/2026:13:55:36 +0300
    dt = datetime.strptime(s, "%d/%b/%Y:%H:%M:%S %z")
    return dt.astimezone(timezone.utc).timestamp()


def _split_request(req):
    parts = req.split()
    if len(parts) != 3:
        return None
    return parts


def analyze(lines, window_seconds=60, threshold=5):
    total = 0
    bad_lines = 0
    status_classes = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
    path_counts = Counter()
    ip_counts = Counter()
    bytes_total = 0
    ip_times = defaultdict(list)

    for raw in lines:
        line = raw.rstrip("\n")
        if line == "":
            bad_lines += 1
            continue
        m = LINE_RE.match(line)
        if not m:
            bad_lines += 1
            continue
        ip = m.group(1)
        time_str = m.group(2)
        request = m.group(3)
        status_str = m.group(4)
        size_str = m.group(5)
        # status numeric
        try:
            status = int(status_str)
        except ValueError:
            bad_lines += 1
            continue
        if status < 100 or status > 599:
            bad_lines += 1
            continue
        rq = _split_request(request)
        if rq is None:
            bad_lines += 1
            continue
        method, path, proto = rq
        # size
        if size_str == "-":
            size = 0
        else:
            try:
                size = int(size_str)
            except ValueError:
                bad_lines += 1
                continue
        # parse time
        try:
            ts = _parse_time(time_str)
        except ValueError:
            bad_lines += 1
            continue
        # path without query
        path = path.split("?", 1)[0]

        total += 1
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
        bytes_total += size
        ip_times[ip].append(ts)

    # top paths
    def top5(counter):
        items = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))
        return [[k, v] for k, v in items[:5]]

    # bursts
    bursts = []
    for ip, times in ip_times.items():
        times_sorted = sorted(times)
        n = len(times_sorted)
        # for each k compute j(k)
        # dense windows intervals
        intervals = []
        j = 0
        for k in range(n):
            if j < k:
                j = k
            while j + 1 < n and times_sorted[j + 1] - times_sorted[k] <= window_seconds:
                j += 1
            cnt = j - k + 1
            if cnt >= threshold:
                intervals.append((k, j))
        # merge intervals sharing index (overlap). Also note j may not monotonic? Use definition.
        # Merge: combine if overlap index (inclusive)
        if not intervals:
            continue
        # sort by start
        intervals.sort()
        merged = [intervals[0]]
        for (a, b) in intervals[1:]:
            last_a, last_b = merged[-1]
            if a <= last_b:  # share index
                merged[-1] = (last_a, max(last_b, b))
            else:
                merged.append((a, b))
        for (a, b) in merged:
            start_ts = times_sorted[a]
            end_ts = times_sorted[b]
            start_str = datetime.fromtimestamp(start_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            end_str = datetime.fromtimestamp(end_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            bursts.append({"ip": ip, "start": start_str, "end": end_str, "count": b - a + 1})

    bursts.sort(key=lambda x: (x["start"], x["ip"]))

    error_rate = 0.0
    if total > 0:
        error_rate = round((status_classes["4xx"] + status_classes["5xx"]) / total, 4)

    result = {
        "total": total,
        "bad_lines": bad_lines,
        "status_classes": status_classes,
        "top_paths": top5(path_counts),
        "top_ips": top5(ip_counts),
        "bytes": bytes_total,
        "error_rate": error_rate,
        "bursts": bursts,
    }
    return result


if __name__ == "__main__":
    path = sys.argv[1]
    window = 60
    thresh = 5
    if len(sys.argv) > 2:
        window = int(sys.argv[2])
    if len(sys.argv) > 3:
        thresh = int(sys.argv[3])
    with open(path, encoding="utf-8") as f:
        res = analyze(f, window, thresh)
    print(json.dumps(res, ensure_ascii=False, indent=2))