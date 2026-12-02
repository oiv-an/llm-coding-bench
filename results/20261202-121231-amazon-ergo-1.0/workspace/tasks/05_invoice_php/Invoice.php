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
            throw new InvalidArgumentException('VAT rate must be 0, 10 or 20');
        }
        $this->vatRate = $vatRate;
    }

    public function addLine(string $name, int $qty, int $unitPrice): void
    {
        $name = trim($name);
        if ($name === '' || $qty < 1 || $unitPrice < 0) {
            throw new InvalidArgumentException('Invalid line');
        }

        foreach ($this->lines as &$line) {
            if ($line['name'] === $name && $line['unit_price'] === $unitPrice) {
                $line['qty'] += $qty;
                unset($line);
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
        $amounts = [];
        $subtotal = 0;
        foreach ($this->lines as $line) {
            $amount = $line['qty'] * $line['unit_price'];
            $amounts[] = $amount;
            $subtotal += $amount;
        }

        $discount = min($this->discountTotal, $subtotal);
        if ($subtotal === 0) {
            $discount = 0;
        }

        $lineDiscounts = array_fill(0, count($this->lines), 0);
        if ($discount > 0) {
            $remainders = [];
            $distributed = 0;
            foreach ($amounts as $i => $amount) {
                $numerator = $discount * $amount;
                $base = intdiv($numerator, $subtotal);
                $lineDiscounts[$i] = $base;
                $distributed += $base;
                $remainders[$i] = $numerator % $subtotal;
            }
            $left = $discount - $distributed;
            $order = array_keys($this->lines);
            usort($order, function (int $a, int $b) use ($remainders): int {
                if ($remainders[$a] === $remainders[$b]) {
                    return $a <=> $b;
                }
                return $remainders[$b] <=> $remainders[$a];
            });
            for ($i = 0; $i < $left; $i++) {
                $lineDiscounts[$order[$i]]++;
            }
        }

        $resultLines = [];
        $total = 0;
        $vatTotal = 0;
        foreach ($this->lines as $i => $line) {
            $amount = $amounts[$i];
            $lineTotal = $amount - $lineDiscounts[$i];
            $vat = intdiv($lineTotal * $this->vatRate * 2 + 100 + $this->vatRate, 2 * (100 + $this->vatRate));
            if ($this->vatRate === 0) {
                $vat = 0;
            }
            $total += $lineTotal;
            $vatTotal += $vat;
            $resultLines[] = [
                'name' => $line['name'],
                'qty' => $line['qty'],
                'unit_price' => $line['unit_price'],
                'amount' => $amount,
                'discount' => $lineDiscounts[$i],
                'total' => $lineTotal,
                'vat' => $vat,
            ];
        }

        return [
            'lines' => $resultLines,
            'subtotal' => $subtotal,
            'discount' => $discount,
            'total' => $total,
            'vat' => $vatTotal,
        ];
    }

    public static function formatMoney(int $kopecks): string
    {
        $sign = $kopecks < 0 ? '-' : '';
        $abs = abs($kopecks);
        $rubles = intdiv($abs, 100);
        $cents = $abs % 100;
        $rublesStr = number_format($rubles, 0, '.', ' ');
        return sprintf('%s%s,%02d', $sign, $rublesStr, $cents);
    }
}
