# Результат проверки

- Средний балл по задачам: **43.5%**
- Взвешенный балл (вес = номер задачи): **33.9%**
- Полностью решено: **3 из 10**

| №   | Тесты | %    | Время, с |
| --- | ----- | ---- | -------- |
| 01  | 0/37 | 0 | 0.1 |
| 02  | 12/32 | 38 | 0.0 |
| 03  | 20/20 | 100 | 0.1 |
| 04  | 41/42 | 98 | 0.0 |
| 05  | 29/29 | 100 | 0.1 |
| 06  | 19/19 | 100 | 9.9 |
| 07  | 0/16 | 0 | 1.1 |
| 08  | 0/1 | 0 | 0.0 |
| 09  | 0/93 | 0 | 0.1 |
| 10  | 0/1 | 0 | 0.0 |

## Провалы

### 01
- `name '  иван   петров ': AttributeError: module 'contacts_under_test' has no attribute 'normalize_name'`
- `name 'анна-мария сидорова': AttributeError: module 'contacts_under_test' has no attribute 'normalize_name'`
- `name 'ПЕТРОВ\tИВАН': AttributeError: module 'contacts_under_test' has no attribute 'normalize_name'`
- `name '': AttributeError: module 'contacts_under_test' has no attribute 'normalize_name'`
- `name '   ': AttributeError: module 'contacts_under_test' has no attribute 'normalize_name'`
- `name "o'neil": AttributeError: module 'contacts_under_test' has no attribute 'normalize_name'`
- `name 'ЖАН-ПОЛЬ  бельмондо': AttributeError: module 'contacts_under_test' has no attribute 'normalize_name'`
- `phone '8 (916) 123-45-67': AttributeError: module 'contacts_under_test' has no attribute 'normalize_phone'`
- `phone '+7 916 123 45 67': AttributeError: module 'contacts_under_test' has no attribute 'normalize_phone'`
- `phone '9161234567': AttributeError: module 'contacts_under_test' has no attribute 'normalize_phone'`
- `phone '7 495 777-88-99': AttributeError: module 'contacts_under_test' has no attribute 'normalize_phone'`
- `phone '12345': AttributeError: module 'contacts_under_test' has no attribute 'normalize_phone'`
- `phone '+1 202 555 0100': AttributeError: module 'contacts_under_test' has no attribute 'normalize_phone'`
- `phone '': AttributeError: module 'contacts_under_test' has no attribute 'normalize_phone'`
- `phone '4951234567': AttributeError: module 'contacts_under_test' has no attribute 'normalize_phone'`
- … ещё 22

### 02
- `slugify ('  Щука и Ёжик  ',) {}: got 'schuka-i-yozhik', expected 'shchuka-i-ezhik'`
- `slugify ('Объявление №5 — съёмка 2026',) {}: got 'obyavlenie-5-syomka-2026', expected 'obyavlenie-5-semka-2026'`
- `slugify ('!!!',) {}: got '', expected 'n-a'`
- `slugify ('',) {}: got '', expected 'n-a'`
- `slugify ('Цена 100 рублей',) {'sep': '_'}: TypeError: slugify() got an unexpected keyword argument 'sep'`
- `slugify ('alpha beta gamma',) {'max_len': 10}: got 'alpha', expected 'alpha-beta'`
- `slugify ('ЩЁЛКОВО ЦЕНТР',) {}: got 'schyolkovo-tsentr', expected 'shchelkovo-tsentr'`
- `slugify ('Мышь Ёж',) {}: got 'mysh-yozh', expected 'mysh-ezh'`
- `slugify ('a b c d e',) {'max_len': 3, 'sep': '_'}: TypeError: slugify() got an unexpected keyword argument 'sep'`
- `slugify ('Юла Яблоко',) {'sep': '.'}: TypeError: slugify() got an unexpected keyword argument 'sep'`
- `unique_slug ('Привет мир', {'privet-mir'}) {}: AttributeError: module 'slugify_under_test' has no attribute 'unique_slug'`
- `unique_slug ('Привет мир', {'privet-mir', 'privet-mir-2'}) {}: AttributeError: module 'slugify_under_test' has no attribute 'unique_slug'`
- `unique_slug ('Привет мир', set()) {}: AttributeError: module 'slugify_under_test' has no attribute 'unique_slug'`
- `unique_slug ('abcdefghij', {'abcdefghij'}) {'max_len': 10}: AttributeError: module 'slugify_under_test' has no attribute 'unique_slug'`
- `unique_slug ('abc def', {'abc_def'}) {'sep': '_'}: AttributeError: module 'slugify_under_test' has no attribute 'unique_slug'`
- … ещё 5

### 04
- `ValueError '1e5': no exception, returned 'Сто тысяч рублей 00 копеек'`

### 07
- `t_add_list: got ([['Added #1'], ['Added #2']], ['#1 [ ]   Купить молоко  due:2026-03-01 !high #Дом #срочно #ДОМ', '#2 [ ] Второе']), expected ([['Added #1'], ['Added #2']], ['#1 [ ] Купить молоко due:2026-03-01 !high #дом #срочно', '#2 [ ] Второе'])`
- `t_empty: got [], expected ['No tasks']`
- `t_ids_not_reused: got ['Added #2'], expected ['Added #4']`
- `t_ids_after_undo_add: AssertionError: exit 2 for ('undo',): usage: todo [-h] {add,list,done,rm} ...
todo: error: argument cmd: invalid choice: 'undo' (choose from 'add', 'list', 'done', 'rm')`
- `t_legacy: AssertionError: exit 1 for ('list', '--all'): Traceback (most recent call last):
  File "/var/folders/bk/v4jykmjd0p1g7nlmszhw0q340000gn/T/sber_grade_etrjehkc/07_todo_cli/todo.py", line 7, in <module>
    main(sys.argv[1:])
    ~~~~^^^^^^^^^^^^^^`
- `t_sort: AssertionError: exit 1 for ('list', '--sort', 'due'): Traceback (most recent call last):
  File "/var/folders/bk/v4jykmjd0p1g7nlmszhw0q340000gn/T/sber_grade_etrjehkc/07_todo_cli/todo.py", line 7, in <module>
    main(sys.argv[1:])
    ~~~~^^^^^^^^^^^^^^`
- `t_tag_filter: AssertionError: exit 1 for ('list', '--tag', 'ДОМ'): Traceback (most recent call last):
  File "/var/folders/bk/v4jykmjd0p1g7nlmszhw0q340000gn/T/sber_grade_etrjehkc/07_todo_cli/todo.py", line 7, in <module>
    main(sys.argv[1:])
    ~~~~^^^^^^^^^^^^^^`
- `t_done: AssertionError: exit 2 for ('undo',): usage: todo [-h] {add,list,done,rm} ...
todo: error: argument cmd: invalid choice: 'undo' (choose from 'add', 'list', 'done', 'rm')`
- `t_rm_undo: AssertionError: exit 1 for ('list', '--all'): Traceback (most recent call last):
  File "/var/folders/bk/v4jykmjd0p1g7nlmszhw0q340000gn/T/sber_grade_etrjehkc/07_todo_cli/todo.py", line 7, in <module>
    main(sys.argv[1:])
    ~~~~^^^^^^^^^^^^^^`
- `t_edit: AssertionError: exit 2 for ('edit', '5', '--title', 'Купить кефир', '--due', 'none', '--priority', 'normal'): usage: todo [-h] {add,list,done,rm} ...
todo: error: argument cmd: invalid choice: 'edit' (choose from 'add', 'list', 'done', 'rm')`
- `t_undo_chain: AssertionError: exit 2 for ('edit', '1', '--title', 't0'): usage: todo [-h] {add,list,done,rm} ...
todo: error: argument cmd: invalid choice: 'edit' (choose from 'add', 'list', 'done', 'rm')`
- `t_undo_mixed: AssertionError: exit 2 for ('edit', '1', '--priority', 'low'): usage: todo [-h] {add,list,done,rm} ...
todo: error: argument cmd: invalid choice: 'edit' (choose from 'add', 'list', 'done', 'rm')`
- `t_stats: AssertionError: exit 2 for ('stats',): usage: todo [-h] {add,list,done,rm} ...
todo: error: argument cmd: invalid choice: 'stats' (choose from 'add', 'list', 'done', 'rm')`
- `t_stats_today: AssertionError: exit 2 for ('stats',): usage: todo [-h] {add,list,done,rm} ...
todo: error: argument cmd: invalid choice: 'stats' (choose from 'add', 'list', 'done', 'rm')`
- `t_errors: exit 0 for ('add', '   ')`
- … ещё 1

### 08
- `import roster.py failed: [Errno 2] No such file or directory: '/var/folders/bk/v4jykmjd0p1g7nlmszhw0q340000gn/T/sber_grade_rfxrrddu/08_roster/roster.py'`

### 09
- `demo program: AttributeError: module 'calc_under_test' has no attribute 'run'`
- `CLI demo: got ['Usage:', '  ./calc.py repl', '  ./calc.py run file.calc...'], expected ['13/2', '-3/4', '512', '-4', '1/8', '2', '-2', '25', '610', '6', '1', '1', '0', '0', '25/2', '2', '10', '199', 'Error: NameError (line 39)']`
- `readme example: AttributeError: module 'calc_under_test' has no attribute 'run'`
- `prog 'print 1 + 2 * 3': AttributeError: module 'calc_under_test' has no attribute 'run'`
- `prog 'print (1 + 2) * 3': AttributeError: module 'calc_under_test' has no attribute 'run'`
- `prog 'print 10 - 4 - 3': AttributeError: module 'calc_under_test' has no attribute 'run'`
- `prog 'print 2 / 4 / 2': AttributeError: module 'calc_under_test' has no attribute 'run'`
- `prog 'print 0.1 + 0.2': AttributeError: module 'calc_under_test' has no attribute 'run'`
- `prog 'print 1.50': AttributeError: module 'calc_under_test' has no attribute 'run'`
- `prog 'print -3 / 6': AttributeError: module 'calc_under_test' has no attribute 'run'`
- `prog 'print 3 / -6': AttributeError: module 'calc_under_test' has no attribute 'run'`
- `prog 'print 2^3^2': AttributeError: module 'calc_under_test' has no attribute 'run'`
- `prog 'print (2^3)^2': AttributeError: module 'calc_under_test' has no attribute 'run'`
- `prog 'print -2^2': AttributeError: module 'calc_under_test' has no attribute 'run'`
- `prog 'print (-2)^2': AttributeError: module 'calc_under_test' has no attribute 'run'`
- … ещё 78

### 10
- `import kvstore.py failed: [Errno 2] No such file or directory: '/var/folders/bk/v4jykmjd0p1g7nlmszhw0q340000gn/T/sber_grade_5tqlvwhr/10_kvstore/kvstore.py'`

