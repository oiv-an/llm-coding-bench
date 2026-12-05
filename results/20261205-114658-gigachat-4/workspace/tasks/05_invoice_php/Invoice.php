<?php

declare(strict_types=1);

final class Invoice
{
    private int $vatRate;
    private array $lines = [];
    private int $discountTotal = 0;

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
        if ($qty < 1 || $unitPrice < 0 || $name === '') {
            throw new InvalidArgumentException('Invalid line arguments');
        }
        foreach ($this->lines as &$line) {
            if ($line['name'] === $name && $line['unit_price'] === $unitPrice) {
                $line['qty'] += $qty;
                return;
            }
        }
        unset($line);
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
        $this->discountTotal += $amount;
    }

    public function totals(): array
    {
        $subtotal = 0;
        foreach ($this->lines as $i => $line) {
            $amount = $line['qty'] * $line['unit_price'];
            $this->lines[$i]['amount'] = $amount;
            $subtotal += $amount;
        }

        $D = min($this->discountTotal, $subtotal);
        if ($subtotal == 0) {
            $D = 0;
        }

        $remains = [];
        $distributed = 0;
        foreach ($this->lines as $i => $line) {
            $base = intdiv($D * $line['amount'], $subtotal);
            $this->lines[$i]['discount'] = $base;
            $distributed += $base;
            $remains[$i] = ($D * $line['amount']) % $subtotal;
        }

        $left = $D - $distributed;
        if ($left > 0) {
            $order = array_keys($remains);
            usort($order, function ($a, $b) use ($remains) {
                if ($remains[$a] !== $remains[$b]) {
                    return $remains[$b] <=> $remains[$a];
                }
                return $a <=> $b;
            });
            foreach ($order as $i) {
                if ($left <= 0) {
                    break;
                }
                $this->lines[$i]['discount'] += 1;
                $left -= 1;
            }
        }

        $vatSum = 0;
        $totalSum = 0;
        $outLines = [];
        foreach ($this->lines as $line) {
            $total = $line['amount'] - $line['discount'];
            $vat = $this->roundHalfUp($total * $this->vatRate / (100 + $this->vatRate));
            $vatSum += $vat;
            $totalSum += $total;
            $outLines[] = [
                'name' => $line['name'],
                'qty' => $line['qty'],
                'unit_price' => $line['unit_price'],
                'amount' => $line['amount'],
                'discount' => $line['discount'],
                'total' => $total,
                'vat' => $vat,
            ];
        }

        return [
            'lines' => $outLines,
            'subtotal' => $subtotal,
            'discount' => $D,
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
        $rubStr = number_format($rub, 0, ',', ' ');
        $kopStr = sprintf('%02d', $kop);
        return $sign . $rubStr . ',' . $kopStr;
    }

    private function roundHalfUp(float $x): int
    {
        if ($x >= 0) {
            return (int) floor($x + 0.5);
        }
        return (int) ceil($x - 0.5);
    }
}
