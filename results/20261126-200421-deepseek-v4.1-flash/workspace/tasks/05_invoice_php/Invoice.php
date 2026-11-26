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
            throw new InvalidArgumentException('Unsupported VAT rate');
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
            throw new InvalidArgumentException('Quantity must be >= 1');
        }
        if ($unitPrice < 0) {
            throw new InvalidArgumentException('Unit price must be >= 0');
        }

        foreach ($this->lines as $i => $line) {
            if ($line['name'] === $name && $line['unit_price'] === $unitPrice) {
                $this->lines[$i]['qty'] += $qty;
                return;
            }
        }

        $this->lines[] = [
            'name' => $name,
            'qty' => $qty,
            'unit_price' => $unitPrice,
        ];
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
        $count = count($this->lines);
        $amounts = [];
        $subtotal = 0;
        foreach ($this->lines as $i => $line) {
            $amount = $line['qty'] * $line['unit_price'];
            $amounts[$i] = $amount;
            $subtotal += $amount;
        }

        $discount = $this->discount;
        if ($subtotal === 0) {
            $discount = 0;
        } elseif ($discount > $subtotal) {
            $discount = $subtotal;
        }
        if ($discount < 0) {
            $discount = 0;
        }

        $lineDiscounts = array_fill(0, $count, 0);
        if ($discount > 0 && $subtotal > 0) {
            $assigned = 0;
            $remainders = [];
            for ($i = 0; $i < $count; $i++) {
                $product = $discount * $amounts[$i];
                $base = intdiv($product, $subtotal);
                $lineDiscounts[$i] = $base;
                $remainders[$i] = $product - $base * $subtotal;
                $assigned += $base;
            }
            $left = $discount - $assigned;

            $order = range(0, $count - 1);
            usort($order, static function (int $a, int $b) use ($remainders): int {
                if ($remainders[$a] !== $remainders[$b]) {
                    return $remainders[$b] <=> $remainders[$a];
                }
                return $a <=> $b;
            });

            foreach ($order as $i) {
                if ($left <= 0) {
                    break;
                }
                $lineDiscounts[$i]++;
                $left--;
            }
        }

        $resultLines = [];
        $vatTotal = 0;
        foreach ($this->lines as $i => $line) {
            $amount = $amounts[$i];
            $lineDiscount = $lineDiscounts[$i];
            $total = $amount - $lineDiscount;
            $vat = self::roundHalfUp($total * $this->vatRate, 100 + $this->vatRate);
            $vatTotal += $vat;
            $resultLines[] = [
                'name' => $line['name'],
                'qty' => $line['qty'],
                'unit_price' => $line['unit_price'],
                'amount' => $amount,
                'discount' => $lineDiscount,
                'total' => $total,
                'vat' => $vat,
            ];
        }

        return [
            'lines' => $resultLines,
            'subtotal' => $subtotal,
            'discount' => $discount,
            'total' => $subtotal - $discount,
            'vat' => $vatTotal,
        ];
    }

    public static function formatMoney(int $kopecks): string
    {
        $sign = $kopecks < 0 ? '-' : '';
        $value = abs($kopecks);
        $rub = intdiv($value, 100);
        $kop = $value % 100;

        $digits = (string) $rub;
        $grouped = '';
        $len = strlen($digits);
        for ($i = 0; $i < $len; $i++) {
            if ($i > 0 && ($len - $i) % 3 === 0) {
                $grouped .= ' ';
            }
            $grouped .= $digits[$i];
        }

        return $sign . $grouped . ',' . str_pad((string) $kop, 2, '0', STR_PAD_LEFT);
    }

    /** Rounds num/den (non-negative) half up to an integer using integer math. */
    private static function roundHalfUp(int $num, int $den): int
    {
        $sign = 1;
        if ($num < 0) {
            $sign = -1;
            $num = -$num;
        }
        return $sign * intdiv(2 * $num + $den, 2 * $den);
    }
}