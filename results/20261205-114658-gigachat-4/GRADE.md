# Результат проверки

- Средний балл по задачам: **86.7%**
- Взвешенный балл (вес = номер задачи): **79.4%**
- Полностью решено: **3 из 10**

| №   | Тесты | %    | Время, с |
| --- | ----- | ---- | -------- |
| 01  | 37/37 | 100 | 0.1 |
| 02  | 32/32 | 100 | 0.0 |
| 03  | 20/20 | 100 | 0.1 |
| 04  | 40/42 | 95 | 0.0 |
| 05  | 28/29 | 97 | 0.1 |
| 06  | 18/19 | 95 | 21.5 |
| 07  | 14/16 | 88 | 2.8 |
| 08  | 19/26 | 73 | 36.8 |
| 09  | 53/93 | 57 | 0.1 |
| 10  | 10/16 | 62 | 4.1 |

## Провалы

### 04
- `value Decimal('999999999999.994'): ValueError: out of range`
- `ValueError '1e5': no exception, returned 'Сто тысяч рублей 00 копеек'`

### 05
- `zero priced lines: DivisionByZeroError Division by zero`

### 06
- `bad lines and 1xx: got (4, 8, {'2xx': 2, '3xx': 0, '4xx': 0, '5xx': 1}, 20, [['/', 3], ['/a', 1]], 0.25), expected (3, 9, {'2xx': 1, '3xx': 0, '4xx': 0, '5xx': 1}, 20, [['/', 2], ['/a', 1]], 0.3333)`

### 07
- `t_sort: got (['#2 [ ] Позвонить бухгалтеру !high #работа', '#7 [ ] z due:2026-01-01', '#5 [ ] Купить молоко due:2026-03-01 !low #дом #срочно', '#6 [ ] Отчёт за квартал due:2026-04-15'], ['#2 [ ] Позвонить бухгалтеру !high #работа', '#6 [ ] Отчёт за квартал due:2026-04-15', '#7 [ ] z due:2026-01-01', '#5 [ ]`
- `t_errors: exit 2 for ('done', 'abc')`

### 08
- `min too large: got ['A', 'B', 'A'], expected None`
- `random small vs brute #4: P2 has 0 shifts`
- `random max size #0: AssertionError: too slow: > 10.0s`
- `random max size #1: AssertionError: too slow: > 10.0s`
- `random max size #2: AssertionError: too slow: > 10.0s`
- `random max size #3: AssertionError: skipped: solve already timed out 3 times`
- `max size uniform: AssertionError: skipped: solve already timed out 3 times`

### 09
- `demo program: got ['Error: SyntaxError (line 11)'], expected ['13/2', '-3/4', '512', '-4', '1/8', '2', '-2', '25', '610', '6', '1', '1', '0', '0', '25/2', '2', '10', '199', 'Error: NameError (line 39)']`
- `CLI demo: got ['Error: SyntaxError (line 11)'], expected ['13/2', '-3/4', '512', '-4', '1/8', '2', '-2', '25', '610', '6', '1', '1', '0', '0', '25/2', '2', '10', '199', 'Error: NameError (line 39)']`
- `readme example: got ['Error: SyntaxError (line 4)'], expected ['5/2', '-4', '2432902008176640000', 'Error: ZeroDivisionError (line 6)']`
- `prog 'print (1 + 2) * 3': got ['Error: SyntaxError (line 1)'], expected ['9']`
- `prog 'print (2^3)^2': got ['Error: SyntaxError (line 1)'], expected ['64']`
- `prog 'print -2^2': got ['4'], expected ['-4']`
- `prog 'print (-2)^2': got ['Error: SyntaxError (line 1)'], expected ['4']`
- `prog 'print (1/2)^-3': got ['Error: SyntaxError (line 1)'], expected ['8']`
- `prog 'print not 0; print not 5; print not not 7': got ['Error: SyntaxError (line 1)'], expected ['1', '0', '1']`
- `prog 'print (1 or 0) and 0': got ['Error: SyntaxError (line 1)'], expected ['0']`
- `prog 'print (if 1 then 2 else 3) * 10': got ['Error: SyntaxError (line 1)'], expected ['20']`
- `prog 'print 1 + (if 1 then 1 else 2)': got ['Error: SyntaxError (line 1)'], expected ['2']`
- `prog 'print abs(-5/3); print min(3, 1/2, 2); print max(-1, -2)': got ['Error: SyntaxError (line 1)'], expected ['5/3', '1/2', '-1']`
- `prog 'fn abs(x) = 42\nprint abs(-1)': got ['Error: SyntaxError (line 1)'], expected ['42']`
- `prog 'fn f() = 7\nprint f()': got ['Error: SyntaxError (line 1)'], expected ['7']`
- … ещё 25

### 10
- `t_tx_nested: got ((None, None, 3, ['c']), (None, 3, ['c']), {'c': 3, 'd': 4}, {'a': 1, 'b': 2}, {'c': 3, 'd': 4}, {'a': 1, 'b': 2}), expected ((None, None, 3, ['c']), (10, None, ['a']), {'a': 10, 'd': 4}, {'a': 1, 'b': 2}, {'a': 10, 'd': 4}, {'a': 10, 'd': 4})`
- `t_delete_in_tx_returns: got [True, False, True, None, None], expected [True, False, True, 2, 1]`
- `t_persist_many: got {'k0': [2891, {'n': 2891}], 'k10': 418.14285714285717, 'k102': 2900, 'k103': 2380, 'k104': 2976, 'k107': None, 'k108': 2585, 'k11': None, 'k110': [2946, {'n': 2946}], 'k111': [2664, {'n': 2664}], 'k112': None, 'k113': [2772, {'n': 2772}], 'k114': 424.85714285714283, 'k115': 411.14285714285717, '`
- `t_truncate_everywhere: cut at 1/2386: write after recovery lost or corrupted`
- `t_garbage_tail: wrong state with garbage b'\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00'`
- `t_kill_during_tx_commit: partial or lost transaction: [] acked=2609`

