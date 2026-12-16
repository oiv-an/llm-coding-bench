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
        $this->lines[] = ['name' => $name, 'qty' => $qty, 'unit_price' => $unitPrice];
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

        $discount = 0;
        if ($subtotal > 0) {
            $discount = min($this->discountTotal, $subtotal);
        }

        $lineDiscounts = array_fill(0, count($this->lines), 0);
        if ($discount > 0 && $subtotal > 0) {
            $remainders = [];
            $distributed = 0;
            foreach ($amounts as $i => $amount) {
                $product = $discount * $amount;
                $share = intdiv($product, $subtotal);
                $lineDiscounts[$i] = $share;
                $distributed += $share;
                $remainders[$i] = $product % $subtotal;
            }
            $left = $discount - $distributed;
            if ($left > 0) {
                $order = array_keys($remainders);
                usort($order, function (int $a, int $b) use ($remainders): int {
                    if ($remainders[$a] !== $remainders[$b]) {
                        return $remainders[$b] <=> $remainders[$a];
                    }
                    return $a <=> $b;
                });
                for ($n = 0; $n < $left && $n < count($order); $n++) {
                    $lineDiscounts[$order[$n]]++;
                }
            }
        }

        $outLines = [];
        $total = 0;
        $vatSum = 0;
        foreach ($this->lines as $i => $line) {
            $amount = $amounts[$i];
            $lineDiscount = $lineDiscounts[$i];
            $lineTotal = $amount - $lineDiscount;
            $vat = $this->vatOf($lineTotal);
            $outLines[] = [
                'name' => $line['name'],
                'qty' => $line['qty'],
                'unit_price' => $line['unit_price'],
                'amount' => $amount,
                'discount' => $lineDiscount,
                'total' => $lineTotal,
                'vat' => $vat,
            ];
            $total += $lineTotal;
            $vatSum += $vat;
        }

        return [
            'lines' => $outLines,
            'subtotal' => $subtotal,
            'discount' => $discount,
            'total' => $total,
            'vat' => $vatSum,
        ];
    }

    private function vatOf(int $total): int
    {
        if ($this->vatRate === 0 || $total <= 0) {
            return 0;
        }
        $den = 100 + $this->vatRate;
        $num = $total * $this->vatRate;
        // ROUND_HALF_UP for non-negative integers: floor(num/den + 0.5)
        return intdiv(2 * $num + $den, 2 * $den);
    }

    public static function formatMoney(int $kopecks): string
    {
        $sign = $kopecks < 0 ? '-' : '';
        $abs = $kopecks < 0 ? -$kopecks : $kopecks;
        $rubles = intdiv($abs, 100);
        $cents = $abs % 100;
        $rublesStr = number_format($rubles, 0, '.', ' ');
        return sprintf('%s%s,%02d', $sign, $rublesStr, $cents);
    }
}
