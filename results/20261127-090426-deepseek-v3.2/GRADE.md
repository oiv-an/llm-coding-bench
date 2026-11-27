# Результат проверки

- Средний балл по задачам: **86.9%**
- Взвешенный балл (вес = номер задачи): **77.5%**
- Полностью решено: **5 из 10**

| №   | Тесты | %    | Время, с |
| --- | ----- | ---- | -------- |
| 01  | 37/37 | 100 | 0.1 |
| 02  | 32/32 | 100 | 0.0 |
| 03  | 20/20 | 100 | 0.1 |
| 04  | 41/42 | 98 | 0.1 |
| 05  | 29/29 | 100 | 0.1 |
| 06  | 18/19 | 95 | 17.7 |
| 07  | 15/16 | 94 | 2.8 |
| 08  | 26/26 | 100 | 14.8 |
| 09  | 77/93 | 83 | 0.1 |
| 10  | 0/1 | 0 | 0.0 |

## Провалы

### 04
- `value Decimal('999999999999.994'): ValueError: Сумма вне допустимого диапазона`

### 06
- `bad lines and 1xx: got (4, 8, {'2xx': 2, '3xx': 0, '4xx': 0, '5xx': 1}, 20, [['/', 3], ['/a', 1]], 0.25), expected (3, 9, {'2xx': 1, '3xx': 0, '4xx': 0, '5xx': 1}, 20, [['/', 2], ['/a', 1]], 0.3333)`

### 07
- `t_errors: file changed by failed ('edit', '2', '--due', '2026-13-01')`

### 09
- `demo program: got ['Error: SyntaxError (line 19)'], expected ['13/2', '-3/4', '512', '-4', '1/8', '2', '-2', '25', '610', '6', '1', '1', '0', '0', '25/2', '2', '10', '199', 'Error: NameError (line 39)']`
- `CLI demo: got ['Error: SyntaxError (line 19)'], expected ['13/2', '-3/4', '512', '-4', '1/8', '2', '-2', '25', '610', '6', '1', '1', '0', '0', '25/2', '2', '10', '199', 'Error: NameError (line 39)']`
- `readme example: got ['5/2', '-4', '2432902008176640000', 'Error: ZeroDivisionError (line 1)'], expected ['5/2', '-4', '2432902008176640000', 'Error: ZeroDivisionError (line 6)']`
- `prog 'fn d(n) = if n == 0 then 0 else 1 + d(n - 1)\nprint d(200)': got ['Error: RecursionError (line 1)'], expected ['Error: RecursionError (line 2)']`
- `prog 'print (1 +\n 2\n +\n 3)': got ['Error: SyntaxError (line 1)'], expected ['6']`
- `prog 'print min(1,\n 2)': got ['Error: SyntaxError (line 1)'], expected ['1']`
- `prog 'print 1\nprint y\nprint 2': got ['1', 'Error: NameError (line 1)'], expected ['1', 'Error: NameError (line 2)']`
- `prog 'print 0 ^ -1': ZeroDivisionError: Fraction(1, 0)`
- `prog 'fn f(a, b) = a\nprint f(1)': got ['Error: TypeError (line 1)'], expected ['Error: TypeError (line 2)']`
- `prog 'print 1\nprint (1 +\n 2 +\n x)\nprint 2': got ['Error: SyntaxError (line 2)'], expected ['1', 'Error: NameError (line 2)']`
- `prog 'fn f(x) = g(x)\nlet z = 0\nprint f(1)': got ['Error: NameError (line 1)'], expected ['Error: NameError (line 3)']`
- `prog 'fn f(x) = x\nprint f(1 / 0)': got ['Error: ZeroDivisionError (line 1)'], expected ['Error: ZeroDivisionError (line 2)']`
- `prog 'print 1\nprint 1 < 2 < 3': got ['1', '1'], expected ['Error: SyntaxError (line 2)']`
- `prog 'print 5.': ValueError: invalid literal for int() with base 10: ''`
- `prog 'print 1\nprint (1 +\n\n 2': got ['Error: SyntaxError (line 2)'], expected ['Error: SyntaxError (line 4)']`
- … ещё 1

### 10
- `import kvstore.py failed: [Errno 2] No such file or directory: '/var/folders/bk/v4jykmjd0p1g7nlmszhw0q340000gn/T/sber_grade_qva9sfii/10_kvstore/kvstore.py'`

