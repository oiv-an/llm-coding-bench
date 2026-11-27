# logstats.py
# Решение задачи 06: анализ access‑лога и поиск всплесков нагрузки.

import sys
import json
import re
from datetime import datetime, timezone, timedelta
from collections import defaultdict, Counter
from typing import Iterable, List, Dict, Tuple

# Регулярное выражение для разбора строки журнала (combined log format)
_LOG_PATTERN = re.compile(
    r'^(?P<ip>\S+) \S+ \S+ \[(?P<time>[^\]]+)\] "(?P<request>[^"]*)" (?P<status>\d{3}) (?P<size>\S+)'
)

# Формат даты в журнале, пример: 10/Mar/2026:13:55:36 +0300
_DATE_FORMAT = "%d/%b/%Y:%H:%M:%S %z"

def _parse_line(line: str) -> Tuple[bool, dict]:
    """Пытается разобрать строку журнала.
    Возвращает (True, data) при успехе, иначе (False, {}).
    data содержит ip, timestamp (datetime), path, status (int), size (int).
    """
    m = _LOG_PATTERN.match(line)
    if not m:
        return False, {}
    try:
        ip = m.group('ip')
        time_str = m.group('time')
        dt = datetime.strptime(time_str, _DATE_FORMAT)
        # Переводим в UTC
        dt = dt.astimezone(timezone.utc)
        request = m.group('request')
        parts = request.split()
        if len(parts) != 3:
            return False, {}
        method, full_path, proto = parts
        path = full_path.split('?', 1)[0]
        status = int(m.group('status'))
        size_raw = m.group('size')
        size = int(size_raw) if size_raw.isdigit() else 0
        return True, {
            'ip': ip,
            'timestamp': dt,
            'path': path,
            'status': status,
            'size': size,
        }
    except Exception:
        return False, {}

def analyze(lines: Iterable[str], window_seconds: int = 60, threshold: int = 5) -> dict:
    total = 0
    bad_lines = 0
    status_classes = {'2xx': 0, '3xx': 0, '4xx': 0, '5xx': 0}
    path_counter = Counter()
    ip_counter = Counter()
    total_bytes = 0
    # Для bursts храним список timestamps по каждому IP (в секундах UTC)
    ip_times: Dict[str, List[int]] = defaultdict(list)

    for raw_line in lines:
        line = raw_line.rstrip('\n')
        ok, data = _parse_line(line)
        if not ok:
            bad_lines += 1
            continue
        # корректная строка
        total += 1
        ip = data['ip']
        ts = int(data['timestamp'].timestamp())
        ip_times[ip].append(ts)
        ip_counter[ip] += 1
        path_counter[data['path']] += 1
        total_bytes += data['size']
        status = data['status']
        if 200 <= status <= 299:
            status_classes['2xx'] += 1
        elif 300 <= status <= 399:
            status_classes['3xx'] += 1
        elif 400 <= status <= 499:
            status_classes['4xx'] += 1
        elif 500 <= status <= 599:
            status_classes['5xx'] += 1
        # статусы 1xx учитываются в total, но не попадают в статусные группы
        # статусы вне 100‑599 уже не попадают сюда, так как regex требует \d{3}

    # top 5 paths и ip
    top_paths = sorted(path_counter.items(), key=lambda x: (-x[1], x[0]))[:5]
    top_ips = sorted(ip_counter.items(), key=lambda x: (-x[1], x[0]))[:5]

    error_requests = status_classes['4xx'] + status_classes['5xx']
    error_rate = round(error_requests / total, 4) if total else 0.0

    # ---------- Вычисление всплесков ----------
    bursts: List[Dict] = []
    for ip, times in ip_times.items():
        if not times:
            continue
        times.sort()
        intervals: List[Tuple[int, int]] = []  # (start_idx, end_idx) индексы в массиве times
        n = len(times)
        j = 0
        for k in range(n):
            # двигаем j как far as possible
            while j < n and times[j] - times[k] <= window_seconds:
                j += 1
            # j теперь указывает на первый элемент за пределами окна
            count = j - k
            if count >= threshold:
                intervals.append((k, j - 1))
        # объединяем пересекающиеся интервалы
        if intervals:
            # сортируем по началу (уже в порядке возрастания k)
            merged: List[Tuple[int, int]] = []
            cur_start, cur_end = intervals[0]
            for a, b in intervals[1:]:
                # если интервалы пересекаются хотя бы в одном индексе
                if a <= cur_end + 1:
                    cur_end = max(cur_end, b)
                else:
                    merged.append((cur_start, cur_end))
                    cur_start, cur_end = a, b
            merged.append((cur_start, cur_end))
            for a, b in merged:
                start_ts = times[a]
                end_ts = times[b]
                bursts.append({
                    'ip': ip,
                    'start': datetime.utcfromtimestamp(start_ts).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'end': datetime.utcfromtimestamp(end_ts).strftime('%Y-%m-%dT%H:%M:%SZ'),
                    'count': b - a + 1,
                })

    # сортируем bursts по start, затем ip
    bursts.sort(key=lambda x: (x['start'], x['ip']))

    result = {
        'total': total,
        'bad_lines': bad_lines,
        'status_classes': status_classes,
        'top_paths': top_paths,
        'top_ips': top_ips,
        'bytes': total_bytes,
        'error_rate': error_rate,
        'bursts': bursts,
    }
    return result

# ---------- CLI ----------
if __name__ == '__main__':
    if len(sys.argv) < 2:
        print('Usage: python3 logstats.py <access.log> [window_seconds] [threshold]')
        sys.exit(1)
    log_path = sys.argv[1]
    win = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    thr = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    with open(log_path, encoding='utf-8') as f:
        result = analyze(f, window_seconds=win, threshold=thr)
    print(json.dumps(result, ensure_ascii=False, indent=2))
