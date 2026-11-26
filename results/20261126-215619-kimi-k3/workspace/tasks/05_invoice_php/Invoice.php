<?php

declare(strict_types=1);

final class Invoice
{
    private int $vatRate;
    private array $lines = [];
    private int $discount = 0;

    public function __construct(int $vatRate = 20)
    {
        if (!in_array($vatRate, [0, 10, 20], true)) {
            throw new InvalidArgumentException('Invalid VAT rate');
        }
        $this->vatRate = $vatRate;
    }

    public function addLine(string $name, int $qty, int $unitPrice): void
    {
        $name = trim($name);
        if ($name === '') {
            throw new InvalidArgumentException('Name is empty');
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
        $subtotal = 0;
        foreach ($this->lines as $line) {
            $subtotal += $line['qty'] * $line['unit_price'];
        }

        $D = min($this->discount, $subtotal);
        if ($subtotal === 0) {
            $D = 0;
        }

        $resultLines = [];
        $discounts = [];
        $remainders = [];
        $sumFloor = 0;

        foreach ($this->lines as $i => $line) {
            $amount = $line['qty'] * $line['unit_price'];
            if ($subtotal > 0) {
                $exact = $D * $amount;
                $floor = intdiv($exact, $subtotal);
                $rem = $exact % $subtotal;
            } else {
                $floor = 0;
                $rem = 0;
            }
            $discounts[$i] = $floor;
            $remainders[$i] = $rem;
            $sumFloor += $floor;
        }

        $left = $D - $sumFloor;
        if ($left > 0) {
            $order = array_keys($remainders);
            usort($order, function ($a, $b) use ($remainders) {
                return $remainders[$b] <=> $remainders[$a];
            });
            foreach ($order as $i) {
                if ($left <= 0) {
                    break;
                }
                if ($remainders[$i] > 0) {
                    $discounts[$i]++;
                    $left--;
                }
            }
        }

        $totalVat = 0;
        foreach ($this->lines as $i => $line) {
            $amount = $line['qty'] * $line['unit_price'];
            $discount = $discounts[$i];
            $total = $amount - $discount;
            $vat = (int) round($total * $this->vatRate / (100 + $this->vatRate), 0, PHP_ROUND_HALF_UP);
            $totalVat += $vat;
            $resultLines[] = [
                'name' => $line['name'],
                'qty' => $line['qty'],
                'unit_price' => $line['unit_price'],
                'amount' => $amount,
                'discount' => $discount,
                'total' => $total,
                'vat' => $vat,
            ];
        }

        return [
            'lines' => $resultLines,
            'subtotal' => $subtotal,
            'discount' => $D,
            'total' => $subtotal - $D,
            'vat' => $totalVat,
        ];
    }

    public static function formatMoney(int $kopecks): string
    {
        $sign = $kopecks < 0 ? '-' : '';
        $abs = abs($kopecks);
        $rub = intdiv($abs, 100);
        $kop = $abs % 100;
        return $sign . number_format($rub, 0, '.', ' ') . ',' . str_pad((string) $kop, 2, '0', STR_PAD_LEFT);
    }
}