# Результат проверки

- Средний балл по задачам: **56.6%**
- Взвешенный балл (вес = номер задачи): **45.9%**
- Полностью решено: **3 из 10**

| №   | Тесты | %    | Время, с |
| --- | ----- | ---- | -------- |
| 01  | 37/37 | 100 | 0.1 |
| 02  | 9/32 | 28 | 0.0 |
| 03  | 20/20 | 100 | 0.1 |
| 04  | 16/42 | 38 | 0.0 |
| 05  | 29/29 | 100 | 0.1 |
| 06  | 13/19 | 68 | 11.9 |
| 07  | 8/16 | 50 | 3.3 |
| 08  | 21/26 | 81 | 37.2 |
| 09  | 1/93 | 1 | 0.1 |
| 10  | 0/1 | 0 | 0.0 |

## Провалы

### 02
- `slugify ('Привет, Мир!',) {}: got 'rivet---ir-', expected 'privet-mir'`
- `slugify ('  Щука и Ёжик  ',) {}: got 'uka-i--zhik--', expected 'shchuka-i-ezhik'`
- `slugify ('Объявление №5 — съёмка 2026',) {}: got 'b-yavlenie--5---s-emka-2026', expected 'obyavlenie-5-semka-2026'`
- `slugify ('Хорошо --- очень!!!',) {}: got 'orosho-----ochen----', expected 'khorosho-ochen'`
- `slugify ('!!!',) {}: got '', expected 'n-a'`
- `slugify ('',) {}: got '', expected 'n-a'`
- `slugify ('Цена 100 рублей',) {'sep': '_'}: got 'ena_100_rubley', expected 'tsena_100_rubley'`
- `slugify ('alpha beta gamma',) {'max_len': 10}: got 'alpha', expected 'alpha-beta'`
- `slugify ('ЩЁЛКОВО ЦЕНТР',) {}: got '', expected 'shchelkovo-tsentr'`
- `slugify ('Подъезд',) {}: got 'od-ezd', expected 'podezd'`
- `slugify ('Мышь Ёж',) {}: got 'ysh---zh', expected 'mysh-ezh'`
- `slugify ('--a--b--',) {}: got 'a--b--', expected 'a-b'`
- `slugify ('😀 эмодзи 😀',) {}: got 'emodzi--', expected 'emodzi'`
- `slugify ('a b c d e',) {'max_len': 3, 'sep': '_'}: got 'a', expected 'a_b'`
- `slugify ('Юла Яблоко',) {'sep': '.'}: got 'la..bloko', expected 'yula.yabloko'`
- … ещё 8

### 04
- `value '1': got 'один рубль 00 копеек', expected 'Один рубль 00 копеек'`
- `value '2.01': got 'два рубля 01 копейка', expected 'Два рубля 01 копейка'`
- `value '11.11': got 'одиннадцать рублей 11 копеек', expected 'Одиннадцать рублей 11 копеек'`
- `value '21.22': got 'двадцать один рубль 22 копейки', expected 'Двадцать один рубль 22 копейки'`
- `value '1 234,50': got 'одна тысяча двести тридцать четыре рубля 50 копеек', expected 'Одна тысяча двести тридцать четыре рубля 50 копеек'`
- `value 2000: got 'две тысячи рублей 00 копеек', expected 'Две тысячи рублей 00 копеек'`
- `value '1000001': got 'один миллион один рубль 00 копеек', expected 'Один миллион один рубль 00 копеек'`
- `value '999999999999.99': got 'девятьсот девяносто девять миллиардов девятьсот девяносто девять миллионов девятьсот девяносто девять тысяч девятьсот девяносто девять рублей 99 копеек', expected 'Девятьсот девяносто девять миллиардов девятьсот девяносто девять миллионов девятьсот девяносто девять тысяч девятьсот девяносто дев`
- `value Decimal('112.12'): got 'сто двенадцать рублей 12 копеек', expected 'Сто двенадцать рублей 12 копеек'`
- `value '1001': got 'одна тысяча один рубль 00 копеек', expected 'Одна тысяча один рубль 00 копеек'`
- `value '2002002': got 'два миллиона две тысячи два рубля 00 копеек', expected 'Два миллиона две тысячи два рубля 00 копеек'`
- `value '5000000000': got 'пять миллиардов 00 копеек', expected 'Пять миллиардов рублей 00 копеек'`
- `value '1000000000': got 'один миллиард 00 копеек', expected 'Один миллиард рублей 00 копеек'`
- `value '21000': got 'двадцать одна тысяч рублей 00 копеек', expected 'Двадцать одна тысяча рублей 00 копеек'`
- `value '11000': got 'одиннадцать тысяч рублей 00 копеек', expected 'Одиннадцать тысяч рублей 00 копеек'`
- … ещё 11

### 06
- `sample status_classes: got {'2xx': 104, '3xx': 11, '4xx': 32, '5xx': 38}, expected {'2xx': 104, '3xx': 11, '4xx': 16, '5xx': 19}`
- `sample bursts: got [{'ip': '203.0.113.99', 'start': '2026-03-10T10:55:03Z', 'end': '2026-03-10T10:55:40Z', 'count': 5}, {'ip': '198.51.100.23', 'start': '2026-03-10T10:57:27Z', 'end': '2026-03-10T10:59:06Z', 'count': 6}, {'ip': '203.0.113.7', 'start': '2026-03-10T10:57:36Z', 'end': '2026-03-10T10:59:29Z', 'count':`
- `sample bursts w=30 t=4: got [{'ip': '203.0.113.99', 'start': '2026-03-10T10:55:23Z', 'end': '2026-03-10T10:55:40Z', 'count': 4}, {'ip': '192.0.2.250', 'start': '2026-03-10T11:00:00Z', 'end': '2026-03-10T11:00:58Z', 'count': 10}, {'ip': '198.51.100.23', 'start': '2026-03-10T11:08:45Z', 'end': '2026-03-10T11:09:42Z', 'count'`
- `CLI with args: got [{'ip': '203.0.113.99', 'start': '2026-03-10T10:55:23Z', 'end': '2026-03-10T10:55:40Z', 'count': 4}, {'ip': '192.0.2.250', 'start': '2026-03-10T11:00:00Z', 'end': '2026-03-10T11:00:58Z', 'count': 10}, {'ip': '198.51.100.23', 'start': '2026-03-10T11:08:45Z', 'end': '2026-03-10T11:09:42Z', 'count'`
- `bad lines and 1xx: got (3, 9, {'2xx': 1, '3xx': 0, '4xx': 0, '5xx': 2}, 20, [['/', 2], ['/a', 1]], 0.3333), expected (3, 9, {'2xx': 1, '3xx': 0, '4xx': 0, '5xx': 1}, 20, [['/', 2], ['/a', 1]], 0.3333)`
- `burst merge and split: got [{'ip': '7.7.7.7', 'start': '2026-01-01T12:00:00Z', 'end': '2026-01-01T12:01:50Z', 'count': 8}, {'ip': '7.7.7.7', 'start': '2026-01-01T12:16:40Z', 'end': '2026-01-01T12:16:44Z', 'count': 5}, {'ip': '7.7.7.7', 'start': '2026-01-01T12:18:20Z', 'end': '2026-01-01T12:18:24Z', 'count': 5}], expected `

### 07
- `t_ids_not_reused: got ['Added #2'], expected ['Added #4']`
- `t_done: AssertionError: exit 1 for ('done', '2'): Error: no such task 2`
- `t_rm_undo: got (['Undone rm #5'], ['#1 [x] Оплатить интернет due:2026-02-01', '#2 [ ] Позвонить бухгалтеру !high #работа', '#6 [ ] Отчёт за квартал due:2026-04-15']), expected (['Undone rm #5'], ['#1 [x] Оплатить интернет due:2026-02-01', '#2 [ ] Позвонить бухгалтеру !high #работа', '#5 [ ] Купить молоко due:2`
- `t_edit: AssertionError: exit 1 for ('edit', '5', '--title', 'Купить кефир', '--due', 'none', '--priority', 'normal'): Error: invalid date none`
- `t_undo_chain: got (['Undone edit #1', 'Undone edit #1', 'Undone edit #1', 'Undone edit #1', 'Undone edit #1', 'Undone edit #1', 'Undone edit #1', 'Undone edit #1', 'Undone edit #1', 'Undone edit #1'], 1, ['#1 [ ] t2']), expected (['Undone edit #1', 'Undone edit #1', 'Undone edit #1', 'Undone edit #1', 'Undone edi`
- `t_undo_mixed: AssertionError: exit 1 for ('edit', '1', '--priority', 'low'): Error: no such task 1`
- `t_errors: exit 0 for ('edit', '2')`
- `t_already_done_not_undoable: AssertionError: exit 1 for ('done', '1'): Error: no such task 1`

### 08
- `random max size #0: AssertionError: too slow: > 10.0s`
- `random max size #1: AssertionError: too slow: > 10.0s`
- `random max size #2: AssertionError: too slow: > 10.0s`
- `random max size #3: AssertionError: skipped: solve already timed out 3 times`
- `max size uniform: AssertionError: skipped: solve already timed out 3 times`

### 09
- `demo program: AttributeError: module 'calc_under_test' has no attribute 'run'. Did you mean '.Interp.run' instead of '.run'?`
- `CLI demo: got [''], expected ['13/2', '-3/4', '512', '-4', '1/8', '2', '-2', '25', '610', '6', '1', '1', '0', '0', '25/2', '2', '10', '199', 'Error: NameError (line 39)']`
- `readme example: AttributeError: module 'calc_under_test' has no attribute 'run'. Did you mean '.Interp.run' instead of '.run'?`
- `prog 'print 1 + 2 * 3': AttributeError: module 'calc_under_test' has no attribute 'run'. Did you mean '.Interp.run' instead of '.run'?`
- `prog 'print (1 + 2) * 3': AttributeError: module 'calc_under_test' has no attribute 'run'. Did you mean '.Interp.run' instead of '.run'?`
- `prog 'print 10 - 4 - 3': AttributeError: module 'calc_under_test' has no attribute 'run'. Did you mean '.Interp.run' instead of '.run'?`
- `prog 'print 2 / 4 / 2': AttributeError: module 'calc_under_test' has no attribute 'run'. Did you mean '.Interp.run' instead of '.run'?`
- `prog 'print 0.1 + 0.2': AttributeError: module 'calc_under_test' has no attribute 'run'. Did you mean '.Interp.run' instead of '.run'?`
- `prog 'print 1.50': AttributeError: module 'calc_under_test' has no attribute 'run'. Did you mean '.Interp.run' instead of '.run'?`
- `prog 'print -3 / 6': AttributeError: module 'calc_under_test' has no attribute 'run'. Did you mean '.Interp.run' instead of '.run'?`
- `prog 'print 3 / -6': AttributeError: module 'calc_under_test' has no attribute 'run'. Did you mean '.Interp.run' instead of '.run'?`
- `prog 'print 2^3^2': AttributeError: module 'calc_under_test' has no attribute 'run'. Did you mean '.Interp.run' instead of '.run'?`
- `prog 'print (2^3)^2': AttributeError: module 'calc_under_test' has no attribute 'run'. Did you mean '.Interp.run' instead of '.run'?`
- `prog 'print -2^2': AttributeError: module 'calc_under_test' has no attribute 'run'. Did you mean '.Interp.run' instead of '.run'?`
- `prog 'print (-2)^2': AttributeError: module 'calc_under_test' has no attribute 'run'. Did you mean '.Interp.run' instead of '.run'?`
- … ещё 77

### 10
- `import kvstore.py failed: [Errno 2] No such file or directory: '/var/folders/bk/v4jykmjd0p1g7nlmszhw0q340000gn/T/sber_grade_j4ggpv4o/10_kvstore/kvstore.py'`

