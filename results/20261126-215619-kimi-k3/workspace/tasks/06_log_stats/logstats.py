import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone

LOG_RE = re.compile(
    r'^(\S+) \S+ \S+ \[([^\]]+)\] "([^"]*)" (\S+) (\S+)(?: "[^"]*" "[^"]*")?.*$'
)


def _parse_time(s):
    return datetime.strptime(s, '%d/%b/%Y:%H:%M:%S %z')


def analyze(lines, window_seconds=60, threshold=5):
    total = 0
    bad = 0
    status_classes = {'2xx': 0, '3xx': 0, '4xx': 0, '5xx': 0}
    path_counts = defaultdict(int)
    ip_counts = defaultdict(int)
    total_bytes = 0
    ip_times = defaultdict(list)

    for raw in lines:
        line = raw.rstrip('\n')
        if not line:
            bad += 1
            continue
        m = LOG_RE.match(line)
        if not m:
            bad += 1
            continue
        ip, ts, req, status_s, size_s = m.groups()
        parts = req.split()
        if len(parts) != 3:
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
        try:
            dt = _parse_time(ts)
        except ValueError:
            bad += 1
            continue
        size = 0 if size_s == '-' else int(size_s)
        path = parts[1].split('?')[0]

        total += 1
        cls = status // 100
        if cls in (2, 3, 4, 5):
            status_classes[f'{cls}xx'] += 1
        path_counts[path] += 1
        ip_counts[ip] += 1
        total_bytes += size
        ip_times[ip].append(dt.timestamp())

    def top5(counts):
        return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]

    err = status_classes['4xx'] + status_classes['5xx']
    error_rate = round(err / total, 4) if total else 0.0

    bursts = []
    for ip, times in ip_times.items():
        times.sort()
        n = len(times)
        intervals = []
        k = 0
        for k in range(n):
            lo, hi = k, n - 1
            j = k
            while lo <= hi:
                mid = (lo + hi) // 2
                if times[mid] - times[k] <= window_seconds:
                    j = mid
                    lo = mid + 1
                else:
                    hi = mid - 1
            if j - k + 1 >= threshold:
                intervals.append((k, j))
        if not intervals:
            continue
        merged = []
        cur_a, cur_b = intervals[0]
        for a, b in intervals[1:]:
            if a <= cur_b:
                cur_b = max(cur_b, b)
            else:
                merged.append((cur_a, cur_b))
                cur_a, cur_b = a, b
        merged.append((cur_a, cur_b))
        for a, b in merged:
            start = datetime.fromtimestamp(times[a], tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            end = datetime.fromtimestamp(times[b], tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            bursts.append({'ip': ip, 'start': start, 'end': end, 'count': b - a + 1})

    bursts.sort(key=lambda b: (b['start'], b['ip']))

    return {
        'total': total,
        'bad_lines': bad,
        'status_classes': status_classes,
        'top_paths': top5(path_counts),
        'top_ips': top5(ip_counts),
        'bytes': total_bytes,
        'error_rate': error_rate,
        'bursts': bursts,
    }


if __name__ == '__main__':
    args = sys.argv[1:]
    if not args:
        print('Usage: python3 logstats.py access.log [window_seconds] [threshold]', file=sys.stderr)
        sys.exit(1)
    window = int(args[1]) if len(args) > 1 else 60
    threshold = int(args[2]) if len(args) > 2 else 5
    with open(args[0], 'r', encoding='utf-8') as f:
        result = analyze(f, window, threshold)
    print(json.dumps(result, ensure_ascii=False, indent=2))
