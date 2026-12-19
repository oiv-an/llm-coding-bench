<?php

declare(strict_types=1);

final class Invoice
{
    private int $vatRate;
    /** @var array<int, array{name: string, qty: int, unit_price: int}> */
    private array $lines = [];
    private int $discountTotal = 0;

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
        if ($qty < 1) {
            throw new InvalidArgumentException('qty must be >= 1');
        }
        if ($unitPrice < 0) {
            throw new InvalidArgumentException('unitPrice must be >= 0');
        }
        if ($name === '') {
            throw new InvalidArgumentException('name must not be empty');
        }
        foreach ($this->lines as $i => $line) {
            if ($line['name'] === $name && $line['unit_price'] === $unitPrice) {
                $this->lines[$i]['qty'] += $qty;
                return;
            }
        }
        $this->lines[] = ['name' => $name, 'qty' => $qty, 'unit_price' => $unitPrice];
    }

    public function applyDiscount(int $amount): void
    {
        if ($amount < 0) {
            throw new InvalidArgumentException('discount must be >= 0');
        }
        $this->discountTotal += $amount;
    }

    public function totals(): array
    {
        $amounts = [];
        $subtotal = 0;
        foreach ($this->lines as $line) {
            $amounts[] = $line['qty'] * $line['unit_price'];
            $subtotal += $amounts[count($amounts) - 1];
        }

        $discount = ($subtotal === 0) ? 0 : min($this->discountTotal, $subtotal);

        $lineDiscounts = array_fill(0, count($this->lines), 0);
        $remainders = array_fill(0, count($this->lines), 0);
        if ($subtotal > 0 && $discount > 0) {
            $allocated = 0;
            foreach ($amounts as $i => $amount) {
                $num = $discount * $amount;
                $lineDiscounts[$i] = intdiv($num, $subtotal);
                $remainders[$i] = $num % $subtotal;
                $allocated += $lineDiscounts[$i];
            }
            $leftover = $discount - $allocated;
            $order = array_keys($this->lines);
            usort($order, function ($a, $b) use ($remainders) {
                if ($remainders[$a] === $remainders[$b]) {
                    return $a <=> $b;
                }
                return $remainders[$b] <=> $remainders[$a];
            });
            foreach ($order as $i) {
                if ($leftover <= 0) {
                    break;
                }
                $lineDiscounts[$i] += 1;
                $leftover -= 1;
            }
        }

        $outLines = [];
        $total = 0;
        $vatTotal = 0;
        foreach ($this->lines as $i => $line) {
            $amount = $amounts[$i];
            $disc = $lineDiscounts[$i];
            $lineTotal = $amount - $disc;
            $vat = self::vatFor($lineTotal, $this->vatRate);
            $total += $lineTotal;
            $vatTotal += $vat;
            $outLines[] = [
                'name' => $line['name'],
                'qty' => $line['qty'],
                'unit_price' => $line['unit_price'],
                'amount' => $amount,
                'discount' => $disc,
                'total' => $lineTotal,
                'vat' => $vat,
            ];
        }

        return [
            'lines' => $outLines,
            'subtotal' => $subtotal,
            'discount' => $discount,
            'total' => $total,
            'vat' => $vatTotal,
        ];
    }

    private static function vatFor(int $total, int $rate): int
    {
        if ($rate === 0) {
            return 0;
        }
        // round half up: floor((total*rate*2 + (100+rate)) / (2*(100+rate)))? Simpler: (2*num + den) / (2*den) floor
        $num = $total * $rate;
        $den = 100 + $rate;
        return intdiv(2 * $num + $den, 2 * $den);
    }

    public static function formatMoney(int $kopecks): string
    {
        $sign = $kopecks < 0 ? '-' : '';
        $abs = abs($kopecks);
        $rubles = intdiv($abs, 100);
        $cents = $abs % 100;
        $digits = (string) $rubles;
        $parts = [];
        while (strlen($digits) > 3) {
            $parts[] = substr($digits, -3);
            $digits = substr($digits, 0, -3);
        }
        $parts[] = $digits;
        $grouped = implode(' ', array_reverse($parts));
        return $sign . $grouped . ',' . str_pad((string) $cents, 2, '0', STR_PAD_LEFT);
    }
}
