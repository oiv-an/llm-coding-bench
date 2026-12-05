# Результат проверки

- Средний балл по задачам: **97.6%**
- Взвешенный балл (вес = номер задачи): **96.6%**
- Полностью решено: **6 из 10**

| №   | Тесты | %    | Время, с |
| --- | ----- | ---- | -------- |
| 01  | 37/37 | 100 | 0.1 |
| 02  | 32/32 | 100 | 0.0 |
| 03  | 20/20 | 100 | 0.1 |
| 04  | 42/42 | 100 | 0.0 |
| 05  | 28/29 | 97 | 0.2 |
| 06  | 19/19 | 100 | 19.8 |
| 07  | 14/16 | 88 | 2.9 |
| 08  | 26/26 | 100 | 12.3 |
| 09  | 91/93 | 98 | 0.1 |
| 10  | 15/16 | 94 | 5.1 |

## Провалы

### 05
- `merge same name+price, trim, case-sensitive: got [["Кофе",9,100],["Кофе",1,150]], expected [["Кофе",8,100],["кофе",1,100],["Кофе",1,150]]`

### 07
- `t_ids_after_undo_add: got ['Added #2'], expected ['Added #3']`
- `t_errors: exit 2 for ('done', 'abc')`

### 09
- `prog 'print --3': got ['Error: SyntaxError (line 1)'], expected ['3']`
- `prog 'print 1 2': got ['1'], expected ['Error: SyntaxError (line 1)']`

### 10
- `t_truncate_everywhere: cut at 1/11194: write after recovery lost or corrupted`

