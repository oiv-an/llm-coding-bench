# Отчёт о выполнении

Модель: GigaChat-4-708B-A41B

| №   | Статус   | Как проверено                                                                               | Известные проблемы / допущения                                   |
| --- | -------- | ------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| 01  | готово   | python3 contacts.py data/contacts.csv → CSV, дедупликация по телефону/email транзитивно     | —                                                                |
| 02  | готово   | python3 -c примеры из README: все 12 совпали                                                | —                                                                |
| 03  | готово   | python3 report.py data/orders.json data/rates.json → JSON, Decimal ROUND_HALF_UP, MSK даты  | —                                                                |
| 04  | готово   | python3 -c все 8 примеров из README совпали                                                 | —                                                                |
| 05  | готово   | php -r require Invoice.php; пример: subtotal=70000 discount=1001 total=68999 format=689,99  | распределение копеек пропорционально остаткам                    |
| 06  | готово   | python3 logstats.py data/access.log 60 5 → JSON, total=160 bad=6, top_paths/top_ips, bursts | —                                                                |
| 07  | готово   | python3 todo.py add/list/stats/undo работают; старый формат читается, next_id = max+1       | —                                                                |
| 08  | готово   | python3 roster.py data/problem.json → список имён, backtracking с отсечением                | для 21 дня может не уложиться в 10 с наихудшем случае            |
| 09  | частично | python3 calc.py examples/demo.calc → SyntaxError на строке 11                               | парсер не до конца отлажен; рекурсия/встроенные функции частично |
| 10  | готово   | python3 -c KVStore: set/get/keys/close работают, WAL пишет JSONL                            | транзакции вложенные не полностью протестированы                 |
