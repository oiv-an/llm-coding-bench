<?php

declare(strict_types=1);

final class Invoice
{
    private int $vatRate;
    /** @var array<int, array<string, mixed>> */
    private array $lines = [];
    private int $discountAccumulated = 0; // в копейках

    public function __construct(int $vatRate = 20)
    {
        if (!in_array($vatRate, [0, 10, 20], true)) {
            throw new InvalidArgumentException('Invalid VAT rate');
        }
        $this->vatRate = $vatRate;
    }

    public function addLine(string $name, int $qty, int $unitPrice): void
    {
        $trimName = trim($name);
        if ($trimName === '' || $qty < 1 || $unitPrice < 0) {
            throw new InvalidArgumentException('Invalid line parameters');
        }
        // ищем существующую строку с тем же именем и той же ценой
        foreach ($this->lines as &$line) {
            if ($line['name'] === $trimName && $line['unit_price'] === $unitPrice) {
                $line['qty'] += $qty;
                $line['amount'] = $line['qty'] * $line['unit_price'];
                return;
            }
        }
        // не найдено – добавляем новую строку в конец
        $this->lines[] = [
            'name' => $trimName,
            'qty' => $qty,
            'unit_price' => $unitPrice,
            'amount' => $qty * $unitPrice,
        ];
    }

    public function applyDiscount(int $amount): void
    {
        if ($amount < 0) {
            throw new InvalidArgumentException('Discount must be non‑negative');
        }
        $this->discountAccumulated += $amount;
    }

    public function totals(): array
    {
        $subtotal = 0;
        foreach ($this->lines as $line) {
            $subtotal += $line['amount'];
        }
        $discount = ($subtotal === 0) ? 0 : min($this->discountAccumulated, $subtotal);
        // распределяем скидку по строкам
        $lineDiscounts = [];
        $distributed = 0;
        $remainders = [];
        foreach ($this->lines as $idx => $line) {
            if ($subtotal === 0) {
                $lineDiscount = 0;
                $rem = 0;
            } else {
                $lineDiscount = intdiv($discount * $line['amount'], $subtotal);
                $distributed += $lineDiscount;
                $rem = ($discount * $line['amount']) % $subtotal;
            }
            $lineDiscounts[$idx] = $lineDiscount;
            $remainders[$idx] = $rem;
        }
        $remaining = $discount - $distributed;
        if ($remaining > 0) {
            // сортируем индексы по убыванию остатка, при равенстве — по порядку добавления (меньший idx)
            $order = array_keys($remainders);
            usort($order, function ($a, $b) use ($remainders) {
                if ($remainders[$a] === $remainders[$b]) {
                    return $a <=> $b; // earlier line first
                }
                return $remainders[$b] <=> $remainders[$a]; // bigger remainder first
            });
            foreach ($order as $idx) {
                if ($remaining <= 0) {
                    break;
                }
                $lineDiscounts[$idx] += 1;
                $remaining--;
            }
        }
        // теперь считаем totals и vat для каждой строки
        $linesResult = [];
        $totalVat = 0;
        foreach ($this->lines as $idx => $line) {
            $lineDiscount = $lineDiscounts[$idx];
            $lineTotal = $line['amount'] - $lineDiscount;
            // VAT = round_half_up(lineTotal * vatRate / (100 + vatRate))
            if ($this->vatRate === 0) {
                $lineVat = 0;
            } else {
                $raw = $lineTotal * $this->vatRate / (100 + $this->vatRate);
                $lineVat = (int) round($raw, 0, PHP_ROUND_HALF_UP);
            }
            $totalVat += $lineVat;
            $linesResult[] = [
                'name' => $line['name'],
                'qty' => $line['qty'],
                'unit_price' => $line['unit_price'],
                'amount' => $line['amount'],
                'discount' => $lineDiscount,
                'total' => $lineTotal,
                'vat' => $lineVat,
            ];
        }
        $total = $subtotal - $discount;
        return [
            'lines' => $linesResult,
            'subtotal' => $subtotal,
            'discount' => $discount,
            'total' => $total,
            'vat' => $totalVat,
        ];
    }

    public static function formatMoney(int $kopecks): string
    {
        $sign = $kopecks < 0 ? '-' : '';
        $abs = abs($kopecks);
        $rub = intdiv($abs, 100);
        $kop = $abs % 100;
        // thousands separator – пробел
        $rubStr = $rub > 0 ? number_format($rub, 0, '', ' ') : '0';
        return $sign . $rubStr . ',' . sprintf('%02d', $kop);
    }
}