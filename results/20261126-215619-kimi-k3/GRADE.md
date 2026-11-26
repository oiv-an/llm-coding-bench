# Результат проверки

- Средний балл по задачам: **95.7%**
- Взвешенный балл (вес = номер задачи): **94.0%**
- Полностью решено: **4 из 10**

| №   | Тесты | %    | Время, с |
| --- | ----- | ---- | -------- |
| 01  | 37/37 | 100 | 0.1 |
| 02  | 32/32 | 100 | 0.0 |
| 03  | 20/20 | 100 | 0.1 |
| 04  | 41/42 | 98 | 0.0 |
| 05  | 29/29 | 100 | 0.1 |
| 06  | 18/19 | 95 | 23.7 |
| 07  | 15/16 | 94 | 3.1 |
| 08  | 21/26 | 81 | 37.0 |
| 09  | 90/93 | 97 | 0.1 |
| 10  | 15/16 | 94 | 36.0 |

## Провалы

### 04
- `ValueError '1e5': no exception, returned 'Сто тысяч рублей 00 копеек'`

### 06
- `bad lines and 1xx: ValueError: invalid literal for int() with base 10: 'abc'`

### 07
- `t_errors: exit 2 for ('done', 'abc')`

### 08
- `random max size #0: AssertionError: too slow: > 10.0s`
- `random max size #1: AssertionError: too slow: > 10.0s`
- `random max size #2: AssertionError: too slow: > 10.0s`
- `random max size #3: AssertionError: skipped: solve already timed out 3 times`
- `max size uniform: AssertionError: skipped: solve already timed out 3 times`

### 09
- `prog 'print 1 2': got ['1'], expected ['Error: SyntaxError (line 1)']`
- `prog 'print 1 + if 1 then 2 else 3': got ['3'], expected ['Error: SyntaxError (line 1)']`
- `prog 'print 1\nprint 2\nprint 1 +\n': got ['Error: SyntaxError (line 4)'], expected ['Error: SyntaxError (line 3)']`

### 10
- `t_truncate_everywhere: cut at 1/11308: write after recovery lost or corrupted`

