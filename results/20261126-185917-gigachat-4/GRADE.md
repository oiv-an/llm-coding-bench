# Результат проверки

- Средний балл по задачам: **76.9%**
- Взвешенный балл (вес = номер задачи): **65.3%**
- Полностью решено: **3 из 10**

| №   | Тесты | %    | Время, с |
| --- | ----- | ---- | -------- |
| 01  | 37/37 | 100 | 0.1 |
| 02  | 32/32 | 100 | 0.0 |
| 03  | 20/20 | 100 | 0.1 |
| 04  | 34/42 | 81 | 0.0 |
| 05  | 28/29 | 97 | 0.2 |
| 06  | 18/19 | 95 | 33.2 |
| 07  | 14/16 | 88 | 2.4 |
| 08  | 7/26 | 27 | 55.9 |
| 09  | 30/93 | 32 | 0.1 |
| 10  | 8/16 | 50 | 5.0 |

## Провалы

### 04
- `value '1 234,50': got 'Одна тысяча Двести тридцать четыре рубля 50 копеек', expected 'Одна тысяча двести тридцать четыре рубля 50 копеек'`
- `value '1000001': got 'Один миллион Один рубль 00 копеек', expected 'Один миллион один рубль 00 копеек'`
- `value '999999999999.99': got 'Девятьсот девяносто девять миллиардов Девятьсот девяносто девять миллионов Девятьсот девяносто девять тысяч Девятьсот девяносто девять рублей 99 копеек', expected 'Девятьсот девяносто девять миллиардов девятьсот девяносто девять миллионов девятьсот девяносто девять тысяч девятьсот девяносто дев`
- `value '1001': got 'Одна тысяча Один рубль 00 копеек', expected 'Одна тысяча один рубль 00 копеек'`
- `value '2002002': got 'Два миллиона Две тысячи Два рубля 00 копеек', expected 'Два миллиона две тысячи два рубля 00 копеек'`
- `value Decimal('999999999999.994'): got 'Девятьсот девяносто девять миллиардов Девятьсот девяносто девять миллионов Девятьсот девяносто девять тысяч Девятьсот девяносто девять рублей 99 копеек', expected 'Девятьсот девяносто девять миллиардов девятьсот девяносто девять миллионов девятьсот девяносто девять тысяч девятьсот девяносто дев`
- `value '17000017': got 'Семнадцать миллионов Семнадцать рублей 00 копеек', expected 'Семнадцать миллионов семнадцать рублей 00 копеек'`
- `ValueError '1e5': no exception, returned 'Сто тысяч рублей 00 копеек'`

### 05
- `zero priced lines: DivisionByZeroError Division by zero`

### 06
- `bad lines and 1xx: got (4, 8, {'2xx': 2, '3xx': 0, '4xx': 0, '5xx': 1}, 20, [['/', 3], ['/a', 1]], 0.25), expected (3, 9, {'2xx': 1, '3xx': 0, '4xx': 0, '5xx': 1}, 20, [['/', 2], ['/a', 1]], 0.3333)`

### 07
- `t_sort: got (['#7 [ ] z due:2026-01-01', '#5 [ ] Купить молоко due:2026-03-01 !low #дом #срочно', '#6 [ ] Отчёт за квартал due:2026-04-15', '#2 [ ] Позвонить бухгалтеру !high #работа'], ['#5 [ ] Купить молоко due:2026-03-01 !low #дом #срочно', '#6 [ ] Отчёт за квартал due:2026-04-15', '#7 [ ] z due:2026-01-`
- `t_errors: exit 2 for ('done', 'abc')`

### 08
- `sample problem: forbidden adjacency on days 0,1`
- `CLI: forbidden adjacency on days 0,1`
- `one person two days: got ['A', 'A'], expected None`
- `min too large: got ['A', 'A', 'B'], expected None`
- `forbidden pair blocks all: got ['A', 'A', 'A'], expected None`
- `spread incl. idle person: forbidden adjacency on days 0,1`
- `zero default cost: got ['A', 'A', 'A', 'B', 'B'], expected None`
- `random small vs brute #0: got ['P2', 'P0', 'P1', 'P1'], expected None`
- `random small vs brute #3: forbidden adjacency on days 3,4`
- `random small vs brute #4: forbidden adjacency on days 0,1`
- `random medium #0: AssertionError: too slow: > 10.0s`
- `random medium #1: AssertionError: too slow: > 10.0s`
- `random medium #3: got ['P0', 'P0', 'P0', 'P1', 'P0', 'P1', 'P2', 'P2', 'P1', 'P2', 'P2', 'P1', 'P0', 'P1', 'P2'], expected None`
- `random medium #4: forbidden adjacency on days 2,3`
- `random max size #0: AssertionError: too slow: > 10.0s`
- … ещё 4

### 09
- `demo program: got ['Error: NameError (line 31)'], expected ['13/2', '-3/4', '512', '-4', '1/8', '2', '-2', '25', '610', '6', '1', '1', '0', '0', '25/2', '2', '10', '199', 'Error: NameError (line 39)']`
- `CLI demo: got ['Error: NameError (line 31)'], expected ['13/2', '-3/4', '512', '-4', '1/8', '2', '-2', '25', '610', '6', '1', '1', '0', '0', '25/2', '2', '10', '199', 'Error: NameError (line 39)']`
- `readme example: got ['Error: ZeroDivisionError (line 6)'], expected ['5/2', '-4', '2432902008176640000', 'Error: ZeroDivisionError (line 6)']`
- `prog 'print 1 + 2 * 3': got [], expected ['7']`
- `prog 'print (1 + 2) * 3': got [], expected ['9']`
- `prog 'print 10 - 4 - 3': got [], expected ['3']`
- `prog 'print 2 / 4 / 2': got [], expected ['1/4']`
- `prog 'print 0.1 + 0.2': got [], expected ['3/10']`
- `prog 'print 1.50': got [], expected ['3/2']`
- `prog 'print -3 / 6': got [], expected ['-1/2']`
- `prog 'print 3 / -6': got [], expected ['-1/2']`
- `prog 'print 2^3^2': got [], expected ['512']`
- `prog 'print (2^3)^2': got [], expected ['64']`
- `prog 'print -2^2': got [], expected ['-4']`
- `prog 'print (-2)^2': got [], expected ['4']`
- … ещё 48

### 10
- `t_copies: got {'l': [1, 2]}, expected {'l': [1]}`
- `t_validation: got ([True, True, 'no exception, returned None', True, True, True], ['ok', 'x']), expected ([True, True, True, True, True, True], ['ok'])`
- `t_tx_nested: got ((None, None, 3, ['c']), (None, 3, ['c']), {'c': 3, 'd': 4}, {'c': 3, 'd': 4}, {'c': 3, 'd': 4}, {'c': 3, 'd': 4}), expected ((None, None, 3, ['c']), (10, None, ['a']), {'a': 10, 'd': 4}, {'a': 1, 'b': 2}, {'a': 10, 'd': 4}, {'a': 10, 'd': 4})`
- `t_delete_in_tx_returns: got [True, False, True, None, None], expected [True, False, True, 2, 1]`
- `t_close_rolls_back: got {'a': 2, 'b': 3}, expected {'a': 1}`
- `t_persist_many: got {'k0': [2891, {'n': 2891}], 'k0t': 464, 'k10': 418.14285714285717, 'k100t': 1852, 'k102': 2900, 'k103': 2380, 'k104': 2976, 'k104t': 608, 'k106t': 1238, 'k107': None, 'k107t': 1262, 'k108': 2585, 'k108t': 2663, 'k109t': 2802, 'k10t': 423, 'k11': None, 'k110': [2946, {'n': 2946}], 'k110t': 2506, `
- `t_truncate_everywhere: cut at 1/22252: write after recovery lost or corrupted`
- `t_garbage_tail: open failed with garbage b'9999 ': AttributeError: 'int' object has no attribute 'get'`

