<?php

declare(strict_types=1);

final class Invoice
{
    private int $vatRate;
    /** @var array<int, array{name:string, qty:int, unit_price:int}> */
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
        if ($qty < 1 || $unitPrice < 0 || $name === '') {
            throw new InvalidArgumentException('Invalid invoice line');
        }
        foreach ($this->lines as &$line) {
            if ($line['name'] === $name && $line['unit_price'] === $unitPrice) {
                $line['qty'] += $qty;
                unset($line);
                return;
            }
        }
        unset($line);
        $this->lines[] = ['name' => $name, 'qty' => $qty, 'unit_price' => $unitPrice];
    }

    public function applyDiscount(int $amount): void
    {
        if ($amount < 0) {
            throw new InvalidArgumentException('Discount must be non-negative');
        }
        $this->discount += $amount;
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
        $discount = min($this->discount, $subtotal);
        $lineDiscounts = array_fill(0, count($this->lines), 0);
        if ($subtotal > 0 && $discount > 0) {
            $remainders = [];
            $allocated = 0;
            foreach ($amounts as $i => $amount) {
                $numerator = $discount * $amount;
                $lineDiscounts[$i] = intdiv($numerator, $subtotal);
                $remainders[$i] = $numerator % $subtotal;
                $allocated += $lineDiscounts[$i];
            }
            $left = $discount - $allocated;
            $indices = array_keys($amounts);
            usort($indices, static fn(int $a, int $b): int => $remainders[$b] <=> $remainders[$a] ?: $a <=> $b);
            for ($i = 0; $i < $left; $i++) {
                $lineDiscounts[$indices[$i]]++;
            }
        }

        $resultLines = [];
        $vatTotal = 0;
        foreach ($this->lines as $i => $line) {
            $amount = $amounts[$i];
            $lineDiscount = $lineDiscounts[$i];
            $total = $amount - $lineDiscount;
            $vat = $this->vatRate === 0 ? 0 : intdiv(2 * $total * $this->vatRate + (100 + $this->vatRate), 2 * (100 + $this->vatRate));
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
        $negative = $kopecks < 0;
        $absolute = abs($kopecks);
        $rubles = intdiv($absolute, 100);
        $cents = $absolute % 100;
        $formatted = number_format($rubles, 0, '', ' ') . ',' . str_pad((string)$cents, 2, '0', STR_PAD_LEFT);
        return ($negative ? '-' : '') . $formatted;
    }
}