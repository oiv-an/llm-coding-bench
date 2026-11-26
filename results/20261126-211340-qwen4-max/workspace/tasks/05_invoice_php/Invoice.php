<?php

declare(strict_types=1);

final class Invoice
{
    private int $vatRate;
    /** @var array<int, array{name: string, qty: int, unit_price: int}> */
    private array $lines = [];
    private int $discount = 0;

    public function __construct(int $vatRate = 20)
    {
        if (!in_array($vatRate, [0, 10, 20], true)) {
            throw new InvalidArgumentException('VAT rate must be 0, 10 or 20');
        }
        $this->vatRate = $vatRate;
    }

    public function addLine(string $name, int $qty, int $unitPrice): void
    {
        $name = trim($name);
        if ($name === '') {
            throw new InvalidArgumentException('Line name must not be empty');
        }
        if ($qty < 1) {
            throw new InvalidArgumentException('qty must be >= 1');
        }
        if ($unitPrice < 0) {
            throw new InvalidArgumentException('unitPrice must be >= 0');
        }
        foreach ($this->lines as &$line) {
            if ($line['name'] === $name && $line['unit_price'] === $unitPrice) {
                $line['qty'] += $qty;
                return;
            }
        }
        unset($line);
        $this->lines[] = ['name' => $name, 'qty' => $qty, 'unit_price' => $unitPrice];
    }

    public function applyDiscount(int $amount): void
    {
        if ($amount < 0) {
            throw new InvalidArgumentException('Discount must be >= 0');
        }
        $this->discount += $amount;
    }

    public function totals(): array
    {
        $amounts = [];
        $subtotal = 0;
        foreach ($this->lines as $i => $line) {
            $amount = $line['qty'] * $line['unit_price'];
            $amounts[$i] = $amount;
            $subtotal += $amount;
        }

        $d = min($this->discount, $subtotal);
        if ($subtotal === 0) {
            $d = 0;
        }

        // Proportional distribution: floor share + largest-remainder pennies.
        $shares = [];
        $remainders = [];
        $assigned = 0;
        foreach ($amounts as $i => $amount) {
            if ($subtotal > 0) {
                $product = $d * $amount;
                $shares[$i] = intdiv($product, $subtotal);
                $remainders[$i] = $product % $subtotal;
            } else {
                $shares[$i] = 0;
                $remainders[$i] = 0;
            }
            $assigned += $shares[$i];
        }
        $left = $d - $assigned;
        if ($left > 0) {
            $order = array_keys($amounts);
            usort($order, function (int $a, int $b) use ($remainders): int {
                return ($remainders[$b] <=> $remainders[$a]) ?: ($a <=> $b);
            });
            for ($k = 0; $k < $left; $k++) {
                $shares[$order[$k]] += 1;
            }
        }

        $outLines = [];
        $totalSum = 0;
        $vatSum = 0;
        foreach ($this->lines as $i => $line) {
            $amount = $amounts[$i];
            $lineDiscount = $shares[$i];
            $total = $amount - $lineDiscount;
            // Prices include VAT; round half up with pure integer math.
            $den = 100 + $this->vatRate;
            $vat = intdiv(2 * $total * $this->vatRate + $den, 2 * $den);
            $outLines[] = [
                'name' => $line['name'],
                'qty' => $line['qty'],
                'unit_price' => $line['unit_price'],
                'amount' => $amount,
                'discount' => $lineDiscount,
                'total' => $total,
                'vat' => $vat,
            ];
            $totalSum += $total;
            $vatSum += $vat;
        }

        return [
            'lines' => $outLines,
            'subtotal' => $subtotal,
            'discount' => $d,
            'total' => $totalSum,
            'vat' => $vatSum,
        ];
    }

    public static function formatMoney(int $kopecks): string
    {
        $sign = $kopecks < 0 ? '-' : '';
        $abs = abs($kopecks);
        $rub = intdiv($abs, 100);
        $kop = $abs % 100;
        // Build thousands groups manually to avoid any float precision loss.
        $digits = (string) $rub;
        $rubStr = strrev(implode(' ', str_split(strrev($digits), 3)));
        return $sign . $rubStr . ',' . str_pad((string) $kop, 2, '0', STR_PAD_LEFT);
    }
}