# Результат проверки

- Средний балл по задачам: **96.9%**
- Взвешенный балл (вес = номер задачи): **95.5%**
- Полностью решено: **6 из 10**

| №   | Тесты | %    | Время, с |
| --- | ----- | ---- | -------- |
| 01  | 37/37 | 100 | 0.1 |
| 02  | 32/32 | 100 | 0.0 |
| 03  | 20/20 | 100 | 0.1 |
| 04  | 41/42 | 98 | 0.0 |
| 05  | 29/29 | 100 | 0.1 |
| 06  | 19/19 | 100 | 10.1 |
| 07  | 14/16 | 88 | 2.8 |
| 08  | 26/26 | 100 | 11.5 |
| 09  | 84/93 | 90 | 0.1 |
| 10  | 15/16 | 94 | 5.1 |

## Провалы

### 04
- `ValueError '1e5': no exception, returned 'Сто тысяч рублей 00 копеек'`

### 07
- `t_ids_after_undo_add: got ['Added #2'], expected ['Added #3']`
- `t_errors: exit 2 for ('done', 'abc')`

### 09
- `prog 'print --3': got ['Error: SyntaxError (line 1)'], expected ['3']`
- `prog 'fn d(n) = if n == 0 then 0 else 1 + d(n - 1)\nprint d(200)': got ['200'], expected ['Error: RecursionError (line 2)']`
- `prog 'print 1\nprint (1 + 2': UnboundLocalError: cannot access local variable 'tokens' where it is not associated with a value`
- `prog 'print 1\n\n\nprint 2 $ 3': UnboundLocalError: cannot access local variable 'tokens' where it is not associated with a value`
- `prog 'print .5': UnboundLocalError: cannot access local variable 'tokens' where it is not associated with a value`
- `prog 'print 5.': UnboundLocalError: cannot access local variable 'tokens' where it is not associated with a value`
- `prog 'print 1 2': got ['1'], expected ['Error: SyntaxError (line 1)']`
- `prog 'print 1\nprint (1 +\n\n 2': UnboundLocalError: cannot access local variable 'tokens' where it is not associated with a value`
- `prog 'print 1)': UnboundLocalError: cannot access local variable 'tokens' where it is not associated with a value`

### 10
- `t_truncate_everywhere: cut at 1/11719: write after recovery lost or corrupted`

