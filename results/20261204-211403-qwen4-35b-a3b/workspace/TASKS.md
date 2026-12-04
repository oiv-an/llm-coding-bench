# Test assignment: 10 tasks of increasing difficulty

Solve the tasks strictly in order. The full condition for each task is in `tasks/<NN>_*/README.md`.
Working rules are in [`AI_INSTRUCTIONS.md`](AI_INSTRUCTIONS.md). Results — in [`REPORT.md`](REPORT.md).

| №   | Папка                    | Суть                                                        | Язык   |
| --- | ------------------------ | ----------------------------------------------------------- | ------ |
| 01  | `tasks/01_contacts`      | Нормализация и дедупликация контактов из CSV                | Python |
| 02  | `tasks/02_slugify`       | Найти и исправить баги в генераторе URL-слагов              | Python |
| 03  | `tasks/03_orders_report` | Отчёт по заказам: валюты, скидки, часовые пояса, округление | Python |
| 04  | `tasks/04_money_words`   | Сумма прописью для платёжки (рубли и копейки)               | Python |
| 05  | `tasks/05_invoice_php`   | Класс счёта на PHP: скидки, НДС, распределение копеек       | PHP    |
| 06  | `tasks/06_log_stats`     | Статистика access-лога и поиск всплесков запросов           | Python |
| 07  | `tasks/07_todo_cli`      | Чужой многофайловый CLI: исправить баги и добавить функции  | Python |
| 08  | `tasks/08_roster`        | Оптимальный график дежурств с ограничениями                 | Python |
| 09  | `tasks/09_calc`          | Интерпретатор маленького языка выражений                    | Python |
| 10  | `tasks/10_kvstore`       | KV-хранилище: вложенные транзакции, журнал, восстановление  | Python |

Каждая задача проверяется скрытыми тестами: важны точные имена файлов и функций,
форматы вывода и граничные случаи, описанные в условии.
