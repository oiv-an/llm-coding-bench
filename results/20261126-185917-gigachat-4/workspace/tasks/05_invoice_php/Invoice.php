<?php

declare(strict_types=1);

final class Invoice
{
    private int $vatRate;
    /** @var array{name: string, qty: int, unit_price: int, amount: int}[] */
    private array $lines = [];
    private int $discount = 0;

    public function __construct(int $vatRate = 20)
    {
        if (!in_array($vatRate, [0, 10, 20], true)) {
            throw new InvalidArgumentException("Invalid VAT rate");
        }
        $this->vatRate = $vatRate;
    }

    public function addLine(string $name, int $qty, int $unitPrice): void
    {
        $name = trim($name);
        if ($name === "") {
            throw new InvalidArgumentException("Empty line name");
        }
        if ($qty < 1) {
            throw new InvalidArgumentException("Qty must be >= 1");
        }
        if ($unitPrice < 0) {
            throw new InvalidArgumentException("Unit price must be >= 0");
        }

        foreach ($this->lines as &$line) {
            if ($line['name'] === $name && $line['unit_price'] === $unitPrice) {
                $line['qty'] += $qty;
                $line['amount'] = $line['qty'] * $unitPrice;
                return;
            }
        }
        unset($line);

        $this->lines[] = [
            'name' => $name,
            'qty' => $qty,
            'unit_price' => $unitPrice,
            'amount' => $qty * $unitPrice,
        ];
    }

    public function applyDiscount(int $amount): void
    {
        if ($amount < 0) {
            throw new InvalidArgumentException("Discount must be >= 0");
        }
        $this->discount += $amount;
    }

    public function totals(): array
    {
        $subtotal = 0;
        foreach ($this->lines as $line) {
            $subtotal += $line['amount'];
        }

        $D = min($this->discount, $subtotal);
        if ($subtotal == 0) {
            $D = 0;
        }

        $lineDiscounts = [];
        $remainders = [];
        foreach ($this->lines as $i => $line) {
            $base = intdiv($D * $line['amount'], $subtotal);
            $lineDiscounts[$i] = $base;
            $remainders[$i] = ($D * $line['amount']) % $subtotal;
        }

        $assigned = array_sum($lineDiscounts);
        $left = $D - $assigned;
        $order = range(0, count($this->lines) - 1);
        usort($order, function ($a, $b) use ($remainders) {
            if ($remainders[$a] !== $remainders[$b]) {
                return $remainders[$b] <=> $remainders[$a];
            }
            return $a <=> $b;
        });
        for ($k = 0; $k < $left; $k++) {
            $lineDiscounts[$order[$k]] += 1;
        }

        $linesOut = [];
        $vatTotal = 0;
        foreach ($this->lines as $i => $line) {
            $total = $line['amount'] - $lineDiscounts[$i];
            $vat = $this->roundHalfUp($total * $this->vatRate / (100 + $this->vatRate));
            $vatTotal += $vat;
            $linesOut[] = [
                'name' => $line['name'],
                'qty' => $line['qty'],
                'unit_price' => $line['unit_price'],
                'amount' => $line['amount'],
                'discount' => $lineDiscounts[$i],
                'total' => $total,
                'vat' => $vat,
            ];
        }

        return [
            'lines' => $linesOut,
            'subtotal' => $subtotal,
            'discount' => $D,
            'total' => $subtotal - $D,
            'vat' => $vatTotal,
        ];
    }

    public static function formatMoney(int $kopecks): string
    {
        $sign = $kopecks < 0 ? "-" : "";
        $abs = abs($kopecks);
        $rub = intdiv($abs, 100);
        $kop = $abs % 100;
        $rubStr = number_format($rub, 0, ",", " ");
        $kopStr = sprintf("%02d", $kop);
        return "{$sign}{$rubStr},{$kopStr}";
    }

    private function roundHalfUp(float $value): int
    {
        return (int) floor($value + 0.5);
    }
}
