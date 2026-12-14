# Результат проверки

- Средний балл по задачам: **92.4%**
- Взвешенный балл (вес = номер задачи): **88.5%**
- Полностью решено: **5 из 10**

| №   | Тесты | %    | Время, с |
| --- | ----- | ---- | -------- |
| 01  | 37/37 | 100 | 0.1 |
| 02  | 32/32 | 100 | 0.0 |
| 03  | 20/20 | 100 | 0.1 |
| 04  | 41/42 | 98 | 0.0 |
| 05  | 29/29 | 100 | 0.1 |
| 06  | 19/19 | 100 | 14.0 |
| 07  | 13/16 | 81 | 2.9 |
| 08  | 19/26 | 73 | 32.6 |
| 09  | 90/93 | 97 | 0.1 |
| 10  | 12/16 | 75 | 5.3 |

## Провалы

### 04
- `value Decimal('999999999999.994'): ValueError: amount out of range`

### 07
- `t_ids_after_undo_add: AssertionError: exit 1 for ('add', 'c'): Traceback (most recent call last):
  File "/var/folders/bk/v4jykmjd0p1g7nlmszhw0q340000gn/T/sber_grade_eurv9qyc/07_todo_cli/todo.py", line 7, in <module>
    main(sys.argv[1:])
    ~~~~^^^^^^^^^^^^^^`
- `t_undo_mixed: AssertionError: exit 1 for ('undo',): Traceback (most recent call last):
  File "/var/folders/bk/v4jykmjd0p1g7nlmszhw0q340000gn/T/sber_grade_eurv9qyc/07_todo_cli/todo.py", line 7, in <module>
    main(sys.argv[1:])
    ~~~~^^^^^^^^^^^^^^`
- `t_errors: exit 2 for ('done', 'abc')`

### 08
- `random small vs brute #4: got (23, 2), expected (20, 2)`
- `random medium #5: got (21, 4), expected (18, 0)`
- `random max size #0: got (61, 7), expected (41, 1)`
- `random max size #1: AssertionError: too slow: > 10.0s`
- `random max size #2: got (59, 6), expected (28, 1)`
- `random max size #3: got (77, 3), expected (56, 1)`
- `max size uniform: AssertionError: too slow: > 10.0s`

### 09
- `prog 'print 1\nprint (1 +\n 2 +\n x)\nprint 2': got ['1', 'Error: NameError (line 4)'], expected ['1', 'Error: NameError (line 2)']`
- `prog 'fn f(x) = g(x)\nlet z = 0\nprint f(1)': got ['Error: NameError (line 1)'], expected ['Error: NameError (line 3)']`
- `deep nesting: RecursionError: maximum recursion depth exceeded`

### 10
- `t_validation: got ([True, True, 'no exception, returned None', True, True, True], ['ok', 'x']), expected ([True, True, True, True, True, True], ['ok'])`
- `t_tx_nested: got ((None, None, 3, ['a', 'c']), (10, None, ['a']), {'a': 10, 'd': 4}, {'a': 1, 'b': 2}, {'a': 10, 'd': 4}, {'a': 10, 'd': 4}), expected ((None, None, 3, ['c']), (10, None, ['a']), {'a': 10, 'd': 4}, {'a': 1, 'b': 2}, {'a': 10, 'd': 4}, {'a': 10, 'd': 4})`
- `t_truncate_everywhere: cut at 1/17989: write after recovery lost or corrupted`
- `t_garbage_tail: open failed with garbage b'9999 ': AttributeError: 'int' object has no attribute 'get'`

