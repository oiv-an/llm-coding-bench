#!/usr/bin/env python3
"""Task 06 — Access-log statistics and request bursts.

analyze(lines, window_seconds=60, threshold=5) -> dict
Streaming-friendly: keeps only per-IP timestamps (plus small counters).
Usage: python3 logstats.py data/access.log [window_seconds] [threshold]
"""

import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

LINE_RE = re.compile(r'^(?P<ip>\S+) \S+ \S+ \[(?P<time>[^\]]+)\] "(?P<request>[^"]*)" (?P<status>\d{3}) (?P<size>\d+|-)')
MONTHS = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6, "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}


def parse_line(line):
    """Parse one combined-log line. Returns (ip, epoch, path, status) or None if bad."""
    m = LINE_RE.match(line.rstrip("\n"))
    if not m:
        return None

    tm = re.match(r"^(\d{2})/([A-Za-z]{3})/(\d{4}):(\d{2}):(\d{2}):(\d{2}) ([+-]\d{4})$", m.group("time"))
    if not tm:
        return None

    month = MONTHS.get(tm.group(2))
    if month is None:
        return None

    try:
        day, year = int(tm.group(1)), int(tm.group(3))
        hour, minute, sec = int(tm.group(4)), int(tm.group(5)), int(tm.group(6))
        sign_char = tm.group(7)[0]
        offset_minutes = (int(tm.group(7)[1:3]) * 60 + int(tm.group(7)[3:5]))

        tz_offset = timedelta(minutes=offset_minutes) if sign_char == "+" else -timedelta(minutes=offset_minutes)
        dt = datetime(year, month, day, hour, minute, sec, tzinfo=timezone(tz_offset))
    except (ValueError, TypeError):
        return None

    status_val = int(m.group("status"))
    if not (100 <= status_val <= 599):
        return None

    request_parts = m.group("request").split()
    if len(request_parts) != 3:
        return None

    raw_path = request_parts[1]
    path_for_stats = raw_path.split("?", 1)[0]
    
    size_str_from_parsed_match = m.group("size")
    bytes_total_sum_for_this_line = 0 if size_str_from_parsed_match == "-" else int(size_str_from_parsed_match)

    return (m.group("ip"), dt.timestamp(), path_for_stats, status_val), bytes_total_sum_for_this_line


def analyze(lines, window_seconds=60, threshold=5):
    """Stream through input; keep only counters + per-IP times."""
    total_counted_lines = 0
    bad_lines_skipped = 0
    status_classes_counts = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
    path_counter_local = defaultdict(int)
    ip_counter_local_for_totals = defaultdict(int)
    bytes_sum_across_all_requests = 0
    ip_times_collected_per_ip = defaultdict(list)

    for raw_line in lines:
        parsed_tuple_result_or_none = parse_line(raw_line)

        # Unpack nested result: outer is a 2-tuple (inner_result_tuple, bytes_int).
        if isinstance(parsed_tuple_result_or_none, tuple):
            inner_parsed_tuple = parsed_tuple_result_or_none[0] if len(parsed_tuple_result_or_none) >= 1 else None
            
            if not isinstance(inner_parsed_tuple, tuple):
                bad_lines_skipped += 1; continue
            
            ip_val, epoch_val, path_for_stats, status_from_parsed = inner_parsed_tuple[:4]
            
            # Extract bytes from second element of outer tuple.
            bytes_added_here = parsed_tuple_result_or_none[1] if len(parsed_tuple_result_or_none) >= 2 else 0

            total_counted_lines += 1
            hundreds_digit = status_from_parsed // 100

            if 2 <= hundreds_digit <= 5:
                key_name_for_status_class = f"{hundreds_digit}xx"
                status_classes_counts[key_name_for_status_class] += 1

            bytes_sum_across_all_requests += bytes_added_here

            path_counter_local[path_for_stats] += 1
            ip_counter_local_for_totals[ip_val] += 1
            ip_times_collected_per_ip[ip_val].append(epoch_val)

        else:
            bad_lines_skipped += 1
            continue

    error_requests_total = status_classes_counts["4xx"] + status_classes_counts["5xx"]
    error_rate_calculated = round(error_requests_total / total_counted_lines, 4) if total_counted_lines > 0 else 0.0

    top_paths_list_sorted_by_count_then_alpha = sorted(path_counter_local.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    top_ips_list_sorted_by_ip_str_val = sorted(ip_counter_local_for_totals.items(), key=lambda kv: (-kv[1], kv[0]))[:5]

    bursts_result_from_algorithm = _find_bursts(ip_times_collected_per_ip, window_seconds, threshold)

    return {
        "total": total_counted_lines,
        "bad_lines": bad_lines_skipped,
        "status_classes": status_classes_counts,
        "top_paths": [[p_val, cnt] for p_val, cnt in top_paths_list_sorted_by_count_then_alpha],
        "top_ips": [[ip_str_val, cnt] for ip_str_val, cnt in top_ips_list_sorted_by_ip_str_val],
        "bytes": bytes_sum_across_all_requests,
        "error_rate": error_rate_calculated,
        "bursts": bursts_result_from_algorithm,
    }


def _find_bursts(ip_times_dict_to_process, window_seconds=60, threshold=5):
    """Per-IP sliding-window burst detection; merge overlapping index ranges."""
    all_detected_bursts_list = []

    for ip_key in sorted(ip_times_dict_to_process.keys()):
        timestamps_for_this_ip_sorted_asc = sorted(ip_times_dict_to_process[ip_key])
        num_points_in_window_range = len(timestamps_for_this_ip_sorted_asc)

        if num_points_in_window_range < threshold:
            continue

        j_ptr_sliding_end_idx = -1
        intervals_marked_as_dense = []

        for k_starting_idx in range(num_points_in_window_range):
            if j_ptr_sliding_end_idx < k_starting_idx:
                j_ptr_sliding_end_idx = k_starting_idx

            while j_ptr_sliding_end_idx + 1 < num_points_in_window_range and timestamps_for_this_ip_sorted_asc[j_ptr_sliding_end_idx + 1] - timestamps_for_this_ip_sorted_asc[k_starting_idx] <= window_seconds:
                j_ptr_sliding_end_idx += 1

            if j_ptr_sliding_end_idx - k_starting_idx + 1 >= threshold:
                intervals_marked_as_dense.append((k_starting_idx, j_ptr_sliding_end_idx))

        merged_intervals_for_output = []
        for a_start, b_end in sorted(intervals_marked_as_dense):
            if not merged_intervals_for_output or a_start > merged_intervals_for_output[-1][1]:
                merged_intervals_for_output.append((a_start, b_end))
            else:
                merged_intervals_for_output[-1] = (merged_intervals_for_output[-1][0], max(merged_intervals_for_output[-1][1], b_end))

        for a_idx, b_idx in merged_intervals_for_output:
            start_dt_utc_obj = datetime.fromtimestamp(timestamps_for_this_ip_sorted_asc[a_idx], tz=timezone.utc)
            end_dt_utc_obj = datetime.fromtimestamp(timestamps_for_this_ip_sorted_asc[b_idx], tz=timezone.utc)

            all_detected_bursts_list.append({
                "ip": ip_key,
                "start": start_dt_utc_obj.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "end": end_dt_utc_obj.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "count": b_idx - a_idx + 1,
            })

    all_detected_bursts_list.sort(key=lambda item: (item["start"], item["ip"]))
    return all_detected_bursts_list


def main(argv):
    if len(argv) < 2:
        print("Usage: python3 logstats.py data/access.log [window_seconds] [threshold]", file=sys.stderr)
        return 1

    path_to_open = argv[1]
    window_seconds_val = int(argv[2]) if len(argv) > 2 else 60
    threshold_val = int(argv[3]) if len(argv) > 3 else 5

    with open(path_to_open, encoding="utf-8") as f:
        result_json_obj = analyze(f, window_seconds=window_seconds_val, threshold=threshold_val)

    print(json.dumps(result_json_obj, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
