#!/usr/bin/env python3
import re
import sys
import json
from datetime import datetime, timezone, timedelta
from collections import defaultdict, deque
from typing import Dict, List, Tuple, Optional, Iterable
import math


def parse_line(line: str) -> Optional[Tuple[str, datetime, str, int, int]]:
    """Распарсить строку лога.
    
    Возвращает (ip, time_utc, path, status, bytes_sent) или None если строка битая.
    """
    line = line.rstrip('\n')
    # простой regex для combined log format
    # IP - - [datetime] "request" status bytes ...
    pattern = r'^(\S+) - - \[([^\]]+)\] "([^"]*)" (\d+) (\S+)(?: .*)?$'
    match = re.match(pattern, line)
    if not match:
        # отладочный вывод
        # print(f"NO MATCH: {line[:80]}")
        return None
    
    ip, raw_time, raw_request, status_str, raw_bytes = match.groups()
    
    # проверка статуса
    try:
        status = int(status_str)
        if not 100 <= status <= 599:
            # print(f"BAD STATUS: {status}")
            return None
    except ValueError:
        return None
    
    # парсинг времени
    # формат: 10/Mar/2026:13:50:03 +0300
    try:
        # уберём часовой пояс из строки
        # разбиваем по пробелу между временем и смещением
        time_parts = raw_time.split()
        if len(time_parts) == 2:
            dt_str, offset_str = time_parts
        else:
            # может быть без смещения? в логе всегда есть
            dt_str = raw_time
            offset_str = '+0000'
        # преобразуем смещение
        sign = 1 if offset_str[0] == '+' else -1
        hours = int(offset_str[1:3])
        minutes = int(offset_str[3:5])
        offset_seconds = sign * (hours * 3600 + minutes * 60)
        # парсим dt_str: 10/Mar/2026:13:50:03
        dt = datetime.strptime(dt_str, '%d/%b/%Y:%H:%M:%S')
        # переводим в UTC
        dt_utc = dt.replace(tzinfo=timezone.utc) - timedelta(seconds=offset_seconds)
    except Exception as e:
        # print(f"TIME PARSE ERROR: {e}")
        return None
    
    # парсинг запроса
    # raw_request: "GET /api/items?page=2 HTTP/1.1"
    req_parts = raw_request.split()
    if len(req_parts) != 3:
        # print(f"BAD REQUEST PARTS: {raw_request}")
        return None
    method, path_with_query, _ = req_parts
    # убираем query string
    path = path_with_query.split('?')[0]
    
    # размер ответа
    try:
        bytes_sent = 0 if raw_bytes == '-' else int(raw_bytes)
    except ValueError:
        bytes_sent = 0
    
    return ip, dt_utc, path, status, bytes_sent


def analyze(lines: Iterable[str], window_seconds: int = 60, threshold: int = 5) -> Dict:
    """Анализ лога."""
    total = 0
    bad_lines = 0
    status_classes = {'2xx': 0, '3xx': 0, '4xx': 0, '5xx': 0}
    path_counts = defaultdict(int)
    ip_counts = defaultdict(int)
    bytes_total = 0
    # времена по IP для всплесков
    ip_times = defaultdict(list)
    
    for idx, line in enumerate(lines):
        parsed = parse_line(line)
        if parsed is None:
            bad_lines += 1
            continue
        
        ip, time_utc, path, status, bytes_sent = parsed
        total += 1
        # класс статуса
        status_hundred = status // 100
        if status_hundred == 2:
            status_classes['2xx'] += 1
        elif status_hundred == 3:
            status_classes['3xx'] += 1
        elif status_hundred == 4:
            status_classes['4xx'] += 1
        elif status_hundred == 5:
            status_classes['5xx'] += 1
        # 1xx игнорируется для статус-классов
        
        path_counts[path] += 1
        ip_counts[ip] += 1
        bytes_total += bytes_sent
        
        # сохраняем время для всплесков
        ip_times[ip].append(time_utc)
    
    # error_rate
    total_errors = status_classes['4xx'] + status_classes['5xx']
    error_rate = round(total_errors / total if total > 0 else 0.0, 4)
    
    # топ путей и IP
    def top_items(counter, limit=5):
        # сортировка по убыванию количества, при равенстве по ключу возрастанию
        items = list(counter.items())
        items.sort(key=lambda x: (-x[1], x[0]))
        return items[:limit]
    
    top_paths = top_items(path_counts)
    top_ips = top_items(ip_counts)
    
    # всплески
    bursts = []
    for ip, times_list in ip_times.items():
        if not times_list:
            continue
        # сортируем по времени (на всякий случай)
        times_list_sorted = sorted(times_list)
        # преобразуем в секунды от эпохи для удобства
        times_sec = [t.timestamp() for t in times_list_sorted]
        n = len(times_sec)
        
        # найдём плотные окна
        dense_windows = []
        j = 0
        for i in range(n):
            # двигаем j пока окно <= window_seconds
            while j < n and times_sec[j] - times_sec[i] <= window_seconds:
                j += 1
            window_size = j - i
            if window_size >= threshold:
                dense_windows.append((i, j - 1))
        
        # объединяем пересекающиеся окна
        merged = []
        for start, end in dense_windows:
            if not merged or start > merged[-1][1] + 1:
                # не пересекается и не примыкает
                merged.append([start, end])
            else:
                # пересекается или примыкает (но по условию даже примыкание не объединяем)
                # однако сказано "отрезки, которые имеют хотя бы один общий индекс"
                # значит примыкание без общего индекса не объединяем
                # проверяем пересечение
                if start <= merged[-1][1]:
                    merged[-1][1] = max(merged[-1][1], end)
                else:
                    merged.append([start, end])
        
        # преобразуем в bursts
        for a, b in merged:
            count = b - a + 1
            start_dt = times_list_sorted[a]
            end_dt = times_list_sorted[b]
            bursts.append({
                'ip': ip,
                'start': start_dt.strftime('%Y-%m-%dT%H:%M:%SZ'),
                'end': end_dt.strftime('%Y-%m-%dT%H:%M:%SZ'),
                'count': count
            })
    
    bursts.sort(key=lambda x: (x['start'], x['ip']))
    
    return {
        'total': total,
        'bad_lines': bad_lines,
        'status_classes': status_classes,
        'top_paths': top_paths,
        'top_ips': top_ips,
        'bytes': bytes_total,
        'error_rate': error_rate,
        'bursts': bursts
    }


def main():
    import sys
    if len(sys.argv) not in (2, 3, 4):
        print('Usage: python3 logstats.py access.log [window_seconds] [threshold]')
        sys.exit(1)
    
    log_path = sys.argv[1]
    window_seconds = int(sys.argv[2]) if len(sys.argv) >= 3 else 60
    threshold = int(sys.argv[3]) if len(sys.argv) >= 4 else 5
    
    with open(log_path, 'r', encoding='utf-8') as f:
        result = analyze(f, window_seconds, threshold)
    
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()