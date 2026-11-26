# Результат проверки

- Средний балл по задачам: **87.3%**
- Взвешенный балл (вес = номер задачи): **85.4%**
- Полностью решено: **4 из 10**

| №   | Тесты | %    | Время, с |
| --- | ----- | ---- | -------- |
| 01  | 35/37 | 95 | 0.1 |
| 02  | 32/32 | 100 | 0.0 |
| 03  | 20/20 | 100 | 0.1 |
| 04  | 41/42 | 98 | 0.0 |
| 05  | 29/29 | 100 | 0.1 |
| 06  | 2/19 | 11 | 3.5 |
| 07  | 14/16 | 88 | 3.2 |
| 08  | 26/26 | 100 | 16.5 |
| 09  | 89/93 | 96 | 0.1 |
| 10  | 14/16 | 88 | 6.0 |

## Провалы

### 01
- `name "o'neil": got "O'Neil", expected "O'neil"`
- `csv quoting: got 'name,phone,email\n"Мария ""Маша"" Иванова",+79000000003,\n"Смит, Джон",+79000000002,j@s.com\n', expected 'name,phone,email\n"Мария ""маша"" Иванова",+79000000003,\n"Смит, Джон",+79000000002,j@s.com\n'`

### 04
- `ValueError '1e5': no exception, returned 'Сто тысяч рублей 00 копеек'`

### 06
- `sample total: got 0, expected 160`
- `sample bad_lines: got 166, expected 6`
- `sample status_classes: got {'2xx': 0, '3xx': 0, '4xx': 0, '5xx': 0}, expected {'2xx': 104, '3xx': 11, '4xx': 16, '5xx': 19}`
- `sample top_paths: got [], expected [['/api/items', 51], ['/api/orders', 27], ['/static/app.js', 26], ['/login', 21], ['/favicon.ico', 20]]`
- `sample top_ips: got [], expected [['198.51.100.23', 38], ['203.0.113.7', 37], ['192.0.2.44', 31], ['203.0.113.99', 25], ['10.0.0.5', 19]]`
- `sample bytes: got 0, expected 388868`
- `sample error_rate: got 0.0, expected 0.2188`
- `sample bursts: got [], expected [{'ip': '203.0.113.99', 'start': '2026-03-10T10:55:03Z', 'end': '2026-03-10T10:55:40Z', 'count': 5}, {'ip': '198.51.100.23', 'start': '2026-03-10T10:57:27Z', 'end': '2026-03-10T10:58:21Z', 'count': 5}, {'ip': '203.0.113.7', 'start': '2026-03-10T10:57:36Z', 'end': '2026-03-10T10:59:2`
- `sample bursts w=30 t=4: got [], expected [{'ip': '203.0.113.99', 'start': '2026-03-10T10:55:23Z', 'end': '2026-03-10T10:55:40Z', 'count': 4}, {'ip': '192.0.2.250', 'start': '2026-03-10T11:00:00Z', 'end': '2026-03-10T11:00:58Z', 'count': 10}, {'ip': '198.51.100.23', 'start': '2026-03-10T11:08:45Z', 'end': '2026-03-10T11:09:`
- `CLI with args: got [], expected [{'ip': '203.0.113.99', 'start': '2026-03-10T10:55:23Z', 'end': '2026-03-10T10:55:40Z', 'count': 4}, {'ip': '192.0.2.250', 'start': '2026-03-10T11:00:00Z', 'end': '2026-03-10T11:00:58Z', 'count': 10}, {'ip': '198.51.100.23', 'start': '2026-03-10T11:08:45Z', 'end': '2026-03-10T11:09:`
- `bad lines and 1xx: got (0, 12, {'2xx': 0, '3xx': 0, '4xx': 0, '5xx': 0}, 0, [], 0.0), expected (3, 9, {'2xx': 1, '3xx': 0, '4xx': 0, '5xx': 1}, 20, [['/', 2], ['/a', 1]], 0.3333)`
- `top ties: got ([], []), expected ([['a', 2], ['b', 2], ['c', 2], ['d', 1], ['e', 1]], [['/x', 2], ['/y', 2], ['/z', 2], ['/u', 1], ['/v', 1]])`
- `burst inclusive window + tz + order: got [], expected [{'ip': '9.9.9.9', 'start': '2026-01-01T12:00:00Z', 'end': '2026-01-01T12:01:00Z', 'count': 5}]`
- `burst merge and split: got [], expected [{'ip': '7.7.7.7', 'start': '2026-01-01T12:00:00Z', 'end': '2026-01-01T12:01:15Z', 'count': 7}, {'ip': '7.7.7.7', 'start': '2026-01-01T12:16:40Z', 'end': '2026-01-01T12:16:44Z', 'count': 5}, {'ip': '7.7.7.7', 'start': '2026-01-01T12:18:20Z', 'end': '2026-01-01T12:18:24Z', 'count': 5`
- `burst tail not included: got [], expected [{'ip': 'x', 'start': '2026-01-01T12:00:00Z', 'end': '2026-01-01T12:00:03Z', 'count': 4}]`
- … ещё 2

### 07
- `t_ids_after_undo_add: got ['Added #2'], expected ['Added #3']`
- `t_errors: exit 2 for ('done', 'abc')`

### 09
- `prog 'print --3': got ['Error: SyntaxError (line 1)'], expected ['3']`
- `prog 'print not 0; print not 5; print not not 7': got ['Error: SyntaxError (line 1)'], expected ['1', '0', '1']`
- `prog 'print 1 2': got ['1'], expected ['Error: SyntaxError (line 1)']`
- `deep nesting: RecursionError: maximum recursion depth exceeded`

### 10
- `t_delete_in_tx_returns: got [False, False, False, 2, 1], expected [True, False, True, 2, 1]`
- `t_truncate_everywhere: cut at 1/16570: write after recovery lost or corrupted`

