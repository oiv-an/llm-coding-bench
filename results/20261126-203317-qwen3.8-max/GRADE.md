# Результат проверки

- Средний балл по задачам: **97.6%**
- Взвешенный балл (вес = номер задачи): **96.2%**
- Полностью решено: **6 из 10**

| №   | Тесты | %    | Время, с |
| --- | ----- | ---- | -------- |
| 01  | 37/37 | 100 | 0.1 |
| 02  | 32/32 | 100 | 0.0 |
| 03  | 20/20 | 100 | 0.1 |
| 04  | 41/42 | 98 | 0.0 |
| 05  | 29/29 | 100 | 0.1 |
| 06  | 19/19 | 100 | 15.1 |
| 07  | 15/16 | 94 | 2.8 |
| 08  | 26/26 | 100 | 13.9 |
| 09  | 90/93 | 97 | 0.1 |
| 10  | 14/16 | 88 | 5.1 |

## Провалы

### 04
- `ValueError '1e5': no exception, returned 'Сто тысяч рублей 00 копеек'`

### 07
- `t_errors: exit 2 for ('done', 'abc')`

### 09
- `prog 'print not 0; print not 5; print not not 7': got ['Error: SyntaxError (line 1)'], expected ['1', '0', '1']`
- `prog 'print 1\n\n;;  ; print 2  # c\n# only comment\n': got ['Error: SyntaxError (line 4)'], expected ['1', '2']`
- `deep nesting: RecursionError: maximum recursion depth exceeded`

### 10
- `t_truncate_everywhere: cut at 1/13690: write after recovery lost or corrupted`
- `t_garbage_tail: open failed with garbage b'yB\xbd\xf2!\x06\xf0\x84wb': UnicodeDecodeError: 'utf-8' codec can't decode byte 0xbd in position 1465: invalid start byte`

