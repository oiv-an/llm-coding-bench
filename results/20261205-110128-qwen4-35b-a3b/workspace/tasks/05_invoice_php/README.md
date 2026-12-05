# 05. Счёт на PHP: скидка, НДС, распределение копеек

Создай файл `Invoice.php` с классом `Invoice` (PHP 8.5, без namespace, без Composer,
`declare(strict_types=1);` в начале файла). Все деньги — **целые копейки** (`int`),
никаких `float`.

## API

```php
final class Invoice
{
    public function __construct(int $vatRate = 20);
    public function addLine(string $name, int $qty, int $unitPrice): void;
    public function applyDiscount(int $amount): void;
    public function totals(): array;
    public static function formatMoney(int $kopecks): string;
}
```

## Правила

**Конструктор.** Допустимые ставки НДС: `0`, `10`, `20`. Иначе — `InvalidArgumentException`.

**`addLine`.** `$qty >= 1`, `$unitPrice >= 0`, `$name` после `trim` непустое — иначе
`InvalidArgumentException`. Имя хранится после `trim`. Если строка с таким же именем
(после `trim`, с учётом регистра) **и такой же ценой** уже есть — увеличить её количество,
позиция строки не меняется. Такое же имя с другой ценой — новая отдельная строка.

**`applyDiscount`.** Скидка на весь счёт в копейках, `$amount >= 0`, иначе
`InvalidArgumentException`. Повторные вызовы **суммируются**. При расчёте итоговая
скидка ограничивается суммой счёта (не может быть больше `subtotal`). Скидку можно
применять до и после добавления строк — считается всё в момент вызова `totals()`.

**Расчёт `totals()`.**
1. `amount` строки = `qty * unitPrice`; `subtotal` = сумма `amount`.
2. Скидка `D` = min(накопленная скидка, `subtotal`). Если `subtotal == 0`, то `D = 0`.
3. Скидка распределяется по строкам **пропорционально `amount`** так, чтобы сумма скидок
   строк была ровно `D`:
   - каждая строка сначала получает `floor(D * amount / subtotal)`;
   - оставшиеся копейки раздаются по одной строкам с наибольшим остатком
     `(D * amount) mod subtotal`; при равных остатках — строке, добавленной раньше.
4. `total` строки = `amount - discount`.
5. Цены **включают** НДС. НДС строки = `total * vatRate / (100 + vatRate)`, округлённое
   до целой копейки по правилу «половина вверх». НДС счёта — **сумма НДС строк**.

Результат `totals()`:

```php
[
    'lines' => [
        ['name' => 'Кофе', 'qty' => 3, 'unit_price' => 15000, 'amount' => 45000,
         'discount' => 1000, 'total' => 44000, 'vat' => 7333],
        // ... в порядке добавления
    ],
    'subtotal' => 45000,
    'discount' => 1000,
    'total'    => 44000,
    'vat'      => 7333,
]
```

Все значения — `int`, кроме `name` (`string`).

**`formatMoney`.** Копейки → строка вида `1 234 567,05`: рубли с пробелом-разделителем
тысяч (обычный пробел U+0020), запятая, ровно две цифры копеек. Отрицательные —
со знаком минус в начале: `-1 000,00`. `0` → `0,00`.

## Пример

```php
$inv = new Invoice(20);
$inv->addLine('Кофе', 3, 15000);
$inv->addLine('Чай', 1, 10000);
$inv->addLine('Кофе', 1, 15000);   // объединится с первой строкой: qty = 4
$inv->applyDiscount(1001);
// subtotal = 70000, discount = 1001
// Кофе: 1001*60000/70000 = 858.0 → 858, остаток 0
// Чай:  1001*10000/70000 = 143.0 → 143, остаток 0
echo Invoice::formatMoney($inv->totals()['total']); // 689,99
```

Проверять можно так: `php -r 'require "Invoice.php"; ...'` или своим скриптом в этой папке.
