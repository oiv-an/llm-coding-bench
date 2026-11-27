<?php

declare(strict_types=1);

final class Invoice
{
    private int $vatRate;
    /** @var array<array{name: string, qty: int, unitPrice: int}> */
    private array $lines = [];
    private int $discount = 0;
    private array $lineKeys = [];

    /**
     * @param int $vatRate допустимые ставки: 0, 10, 20
     * @throws \InvalidArgumentException
     */
    public function __construct(int $vatRate = 20)
    {
        if (!in_array($vatRate, [0, 10, 20], true)) {
            throw new \InvalidArgumentException('Недопустимая ставка НДС');
        }
        $this->vatRate = $vatRate;
    }

    /**
     * Добавить строку в счёт.
     *
     * @param string $name название товара (после trim не должно быть пустым)
     * @param int $qty количество (>= 1)
     * @param int $unitPrice цена за единицу в копейках (>= 0)
     * @throws \InvalidArgumentException
     */
    public function addLine(string $name, int $qty, int $unitPrice): void
    {
        $name = trim($name);
        if ($name === '') {
            throw new \InvalidArgumentException('Название не может быть пустым');
        }
        if ($qty < 1) {
            throw new \InvalidArgumentException('Количество должно быть >= 1');
        }
        if ($unitPrice < 0) {
            throw new \InvalidArgumentException('Цена за единицу должна быть >= 0');
        }

        $key = $name . '|' . $unitPrice;
        if (isset($this->lineKeys[$key])) {
            // объединить с существующей строкой
            $idx = $this->lineKeys[$key];
            $this->lines[$idx]['qty'] += $qty;
        } else {
            // новая строка
            $idx = count($this->lines);
            $this->lines[] = [
                'name' => $name,
                'qty' => $qty,
                'unitPrice' => $unitPrice,
            ];
            $this->lineKeys[$key] = $idx;
        }
    }

    /**
     * Применить скидку (в копейках).
     *
     * @param int $amount величина скидки (>= 0)
     * @throws \InvalidArgumentException
     */
    public function applyDiscount(int $amount): void
    {
        if ($amount < 0) {
            throw new \InvalidArgumentException('Скидка должна быть >= 0');
        }
        $this->discount += $amount;
    }

    /**
     * Рассчитать итоги счёта.
     *
     * @return array{
     *     lines: array<array{name: string, qty: int, unit_price: int, amount: int, discount: int, total: int, vat: int}>,
     *     subtotal: int,
     *     discount: int,
     *     total: int,
     *     vat: int
     * }
     */
    public function totals(): array
    {
        // 1. amount строки
        $linesResult = [];
        $subtotal = 0;
        foreach ($this->lines as $line) {
            $amount = $line['qty'] * $line['unitPrice'];
            $linesResult[] = [
                'name' => $line['name'],
                'qty' => $line['qty'],
                'unit_price' => $line['unitPrice'],
                'amount' => $amount,
                'discount' => 0,
                'total' => 0,
                'vat' => 0,
            ];
            $subtotal += $amount;
        }

        // 2. скидка D
        $D = min($this->discount, $subtotal);
        if ($subtotal === 0) {
            $D = 0;
        }

        // 3. распределение скидки
        if ($D > 0 && $subtotal > 0) {
            $allocated = 0;
            $remainders = [];
            $idx = 0;
            foreach ($linesResult as &$line) {
                $amount = $line['amount'];
                // floor(D * amount / subtotal)
                $discountPart = (int) floor($D * $amount / $subtotal);
                $line['discount'] = $discountPart;
                $allocated += $discountPart;
                // остаток (D * amount) % subtotal
                $remainder = ($D * $amount) % $subtotal;
                $remainders[] = ['idx' => $idx, 'remainder' => $remainder];
                $idx++;
            }
            unset($line);

            // раздать оставшиеся копейки
            $remainingKopecks = $D - $allocated;
            if ($remainingKopecks > 0) {
                usort($remainders, function ($a, $b) {
                    // сортируем по убыванию остатка, при равенстве — по индексу (добавленные раньше)
                    if ($a['remainder'] === $b['remainder']) {
                        return $a['idx'] <=> $b['idx'];
                    }
                    return $b['remainder'] <=> $a['remainder'];
                });
                for ($i = 0; $i < $remainingKopecks; $i++) {
                    $linesResult[$remainders[$i]['idx']]['discount']++;
                }
            }
        }

        // 4. total и НДС
        $totalVat = 0;
        $total = 0;
        foreach ($linesResult as &$line) {
            $line['total'] = $line['amount'] - $line['discount'];
            // НДС строки: total * vatRate / (100 + vatRate) с округлением до копейки (ROUND_HALF_UP)
            if ($this->vatRate > 0) {
                // вычисляем с использованием целых чисел
                // vat = round(total * vatRate / (100 + vatRate))
                // используем функцию round для целых копеек, но нужно избежать float
                // используем bcmul? нет, стандартными средствами:
                $vatUnrounded = $line['total'] * $this->vatRate;
                $denominator = 100 + $this->vatRate;
                // округление "half up": (vatUnrounded + denominator/2) / denominator
                $line['vat'] = (int) round($vatUnrounded / $denominator);
                // в PHP round использует "half up"? Да, по умолчанию mode PHP_ROUND_HALF_UP.
            } else {
                $line['vat'] = 0;
            }
            $totalVat += $line['vat'];
            $total += $line['total'];
        }
        unset($line);

        // итоговые поля
        return [
            'lines' => array_map(function ($line) {
                return [
                    'name' => $line['name'],
                    'qty' => $line['qty'],
                    'unit_price' => $line['unit_price'],
                    'amount' => $line['amount'],
                    'discount' => $line['discount'],
                    'total' => $line['total'],
                    'vat' => $line['vat'],
                ];
            }, $linesResult),
            'subtotal' => $subtotal,
            'discount' => $D,
            'total' => $total,
            'vat' => $totalVat,
        ];
    }

    /**
     * Форматировать сумму в копейках в строку вида "1 234 567,05".
     *
     * @param int $kopecks сумма в копейках (может быть отрицательной)
     */
    public static function formatMoney(int $kopecks): string
    {
        $sign = $kopecks < 0 ? '-' : '';
        $abs = abs($kopecks);
        $rub = (int) floor($abs / 100);
        $kop = $abs % 100;

        // форматирование рублей с пробелом-разделителем тысяч
        $rubStr = (string) $rub;
        $result = '';
        $len = strlen($rubStr);
        for ($i = 0; $i < $len; $i++) {
            if ($i > 0 && ($len - $i) % 3 === 0) {
                $result .= ' ';
            }
            $result .= $rubStr[$i];
        }
        if ($result === '') {
            $result = '0';
        }

        return $sign . $result . ',' . sprintf('%02d', $kop);
    }
}