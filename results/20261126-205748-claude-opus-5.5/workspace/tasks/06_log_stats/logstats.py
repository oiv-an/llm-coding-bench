"""Access log statistics and burst detection."""
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

_LINE_RE = re.compile(
    r'^(\S+) \S+ \S+ \[([^\]]+)\] "([^"]*)" (\S+) (\S+)'
    r'(?: "(?:[^"\\]|\\.)*" "(?:[^"\\]|\\.)*")?\s*$'
)
_TIME_RE = re.compile(
    r"^(\d{1,2})/([A-Za-z]{3})/(\d{4}):(\d{2}):(\d{2}):(\d{2}) ([+-])(\d{2})(\d{2})$"
)
_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _parse_time(s: str):
    m = _TIME_RE.match(s.strip())
    if not m:
        return None
    day, mon, year, hh, mm, ss, sign, oh, om = m.groups()
    month = _MONTHS.get(mon.lower())
    if month is None:
        return None
    try:
        offset = timedelta(hours=int(oh), minutes=int(om))
        if sign == "-":
            offset = -offset
        dt = datetime(int(year), month, int(day), int(hh), int(mm), int(ss),
                      tzinfo=timezone(offset))
    except ValueError:
        return None
    return int((dt - _EPOCH).total_seconds())


def _parse_line(line):
    if not isinstance(line, str):
        try:
            line = line.decode("utf-8", "replace")
        except AttributeError:
            return None
    line = line.rstrip("\r\n")
    m = _LINE_RE.match(line)
    if not m:
        return None
    ip, ts, request, status_s, size_s = m.groups()
    t = _parse_time(ts)
    if t is None:
        return None
    parts = request.split()
    if len(parts) != 3:
        return None
    path = parts[1].split("?", 1)[0]
    if not status_s.isdigit():
        return None
    status = int(status_s)
    if not 100 <= status <= 599:
        return None
    if size_s == "-":
        size = 0
    elif size_s.isdigit():
        size = int(size_s)
    else:
        return None
    return ip, t, path, status, size


def _fmt_ts(t: int) -> str:
    return (_EPOCH + timedelta(seconds=t)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _bursts_for(times, window, threshold):
    times.sort()
    n = len(times)
    out = []
    if n == 0 or threshold > n and threshold > 0:
        return out
    cur_a = cur_b = None
    j = 0
    for k in range(n):
        if j < k:
            j = k
        while j + 1 < n and times[j + 1] - times[k] <= window:
            j += 1
        if j - k + 1 >= threshold:
            if cur_a is not None and k <= cur_b:
                if j > cur_b:
                    cur_b = j
            else:
                if cur_a is not None:
                    out.append((cur_a, cur_b))
                cur_a, cur_b = k, j
    if cur_a is not None:
        out.append((cur_a, cur_b))
    return [(times[a], times[b], b - a + 1) for a, b in out]


def _top(counter, limit=5):
    return [[k, v] for k, v in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]]


def analyze(lines, window_seconds: int = 60, threshold: int = 5) -> dict:
    total = 0
    bad = 0
    classes = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
    paths = defaultdict(int)
    ips = defaultdict(int)
    times = defaultdict(list)
    nbytes = 0
    errors = 0

    for line in lines:
        rec = _parse_line(line)
        if rec is None:
            bad += 1
            continue
        ip, t, path, status, size = rec
        total += 1
        cls = status // 100
        if cls >= 2:
            classes[f"{cls}xx"] += 1
        if cls in (4, 5):
            errors += 1
        paths[path] += 1
        ips[ip] += 1
        times[ip].append(t)
        nbytes += size

    bursts = []
    for ip, ts in times.items():
        for start, end, count in _bursts_for(ts, window_seconds, threshold):
            bursts.append((start, ip, end, count))
    bursts.sort(key=lambda b: (b[0], b[1]))

    return {
        "total": total,
        "bad_lines": bad,
        "status_classes": classes,
        "top_paths": _top(paths),
        "top_ips": _top(ips),
        "bytes": nbytes,
        "error_rate": round(errors / total, 4) if total else 0.0,
        "bursts": [
            {"ip": ip, "start": _fmt_ts(s), "end": _fmt_ts(e), "count": c}
            for s, ip, e, c in bursts
        ],
    }


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not 1 <= len(argv) <= 3:
        print("usage: python3 logstats.py access.log [window_seconds] [threshold]", file=sys.stderr)
        return 2
    window = int(argv[1]) if len(argv) > 1 else 60
    threshold = int(argv[2]) if len(argv) > 2 else 5
    with open(argv[0], encoding="utf-8", errors="replace") as f:
        result = analyze(f, window, threshold)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
