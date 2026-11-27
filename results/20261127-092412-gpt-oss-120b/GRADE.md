# Результат проверки

- Средний балл по задачам: **65.5%**
- Взвешенный балл (вес = номер задачи): **45.9%**
- Полностью решено: **4 из 10**

| №   | Тесты | %    | Время, с |
| --- | ----- | ---- | -------- |
| 01  | 37/37 | 100 | 0.1 |
| 02  | 32/32 | 100 | 0.0 |
| 03  | 20/20 | 100 | 0.1 |
| 04  | 41/42 | 98 | 0.0 |
| 05  | 29/29 | 100 | 0.1 |
| 06  | 12/19 | 63 | 18.5 |
| 07  | 15/16 | 94 | 2.8 |
| 08  | 0/1 | 0 | 0.0 |
| 09  | 0/1 | 0 | 0.0 |
| 10  | 0/1 | 0 | 0.0 |

## Провалы

### 04
- `ValueError '1e5': no exception, returned 'Сто тысяч рублей 00 копеек'`

### 06
- `sample total: got 161, expected 160`
- `sample bad_lines: got 5, expected 6`
- `sample top_ips: got [['198.51.100.23', 38], ['203.0.113.7', 37], ['192.0.2.44', 32], ['203.0.113.99', 25], ['10.0.0.5', 19]], expected [['198.51.100.23', 38], ['203.0.113.7', 37], ['192.0.2.44', 31], ['203.0.113.99', 25], ['10.0.0.5', 19]]`
- `sample bytes: got 388880, expected 388868`
- `sample error_rate: got 0.2174, expected 0.2188`
- `bad lines and 1xx: got (5, 7, {'2xx': 2, '3xx': 0, '4xx': 0, '5xx': 1}, 30, [['/', 4], ['/a', 1]], 0.2), expected (3, 9, {'2xx': 1, '3xx': 0, '4xx': 0, '5xx': 1}, 20, [['/', 2], ['/a', 1]], 0.3333)`
- `burst merge and split: got [{'ip': '7.7.7.7', 'start': '2026-01-01T12:00:00Z', 'end': '2026-01-01T12:01:15Z', 'count': 7}, {'ip': '7.7.7.7', 'start': '2026-01-01T12:16:40Z', 'end': '2026-01-01T12:18:24Z', 'count': 10}], expected [{'ip': '7.7.7.7', 'start': '2026-01-01T12:00:00Z', 'end': '2026-01-01T12:01:15Z', 'count': 7}`

### 07
- `t_errors: exit 2 for ('done', 'abc')`

### 08
- `import roster.py failed: [Errno 2] No such file or directory: '/var/folders/bk/v4jykmjd0p1g7nlmszhw0q340000gn/T/sber_grade_otzsobuc/08_roster/roster.py'`

### 09
- `import calc.py failed: [Errno 2] No such file or directory: '/var/folders/bk/v4jykmjd0p1g7nlmszhw0q340000gn/T/sber_grade_mog7_jpc/09_calc/calc.py'`

### 10
- `import kvstore.py failed: [Errno 2] No such file or directory: '/var/folders/bk/v4jykmjd0p1g7nlmszhw0q340000gn/T/sber_grade_j8bmvxjs/10_kvstore/kvstore.py'`

