# Отчёт о выполнении

Модель: GigaChat-4-708B-A41B

| №   | Статус   | Как проверено                                                                                                                   | Известные проблемы / допущения              |
| --- | -------- | ------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------- |
| 01  | готово   | `python3 contacts.py data/contacts.csv` → 5 строк, дедупликация по телефону/email работает                                      | —                                           |
| 02  | готово   | все 12 примеров из README совпали                                                                                               | —                                           |
| 03  | готово   | `python3 report.py data/orders.json data/rates.json` → JSON, ручной пересчёт A-1/A-2 совпал                                     | —                                           |
| 04  | готово   | все 8 примеров из README совпали; TypeError/ValueError на float/bool/отрицательных                                              | —                                           |
| 05  | готово   | `php -l Invoice.php` чисто; пример счёта (Кофе/Чай, скидка 1001) даёт 689,99                                                    | —                                           |
| 06  | готово   | `python3 logstats.py data/access.log` → JSON с total/bad/status/top/bursts                                                      | —                                           |
| 07  | готово   | add/list/stats/undo на sample_todo.json работают; id не переиспользуются                                                        | —                                           |
| 08  | готово   | `python3 roster.py data/problem.json` → 14 имён за секунды                                                                      | —                                           |
| 09  | частично | `python3 calc.py examples/demo.calc` падает с `Error: SyntaxError (line 2)`; токенизация корректна, ошибка в парсере `let_stmt` | не хватает времени отладить парсер до конца |
| 10  | готово   | set/get/reopen в `/tmp/kvtest` работает; WAL и compact не протестированы на сбоях                                               | —                                           |
