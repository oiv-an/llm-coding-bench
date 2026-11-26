<?php

declare(strict_types=1);

final class Invoice
{
    private const ALLOWED_VAT = [0, 10, 20];

    private int $vatRate;

    /** @var list<array{name: string, qty: int, unit_price: int}> */
    private array $lines = [];

    private int $discount = 0;

    public function __construct(int $vatRate = 20)
    {
        if (!in_array($vatRate, self::ALLOWED_VAT, true)) {
            throw new InvalidArgumentException("Unsupported VAT rate: {$vatRate}");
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
        $this->discount += $amount;
    }

    public function totals(): array
    {
        $amounts = [];
        $subtotal = 0;
        foreach ($this->lines as $line) {
            $a = $line['qty'] * $line['unit_price'];
            $amounts[] = $a;
            $subtotal += $a;
        }

        $d = $subtotal === 0 ? 0 : min($this->discount, $subtotal);

        $discounts = array_fill(0, count($amounts), 0);
        if ($d > 0) {
            $remainders = [];
            $given = 0;
            foreach ($amounts as $i => $a) {
                $num = $d * $a;
                $discounts[$i] = intdiv($num, $subtotal);
                $remainders[$i] = $num % $subtotal;
                $given += $discounts[$i];
            }
            $left = $d - $given;
            if ($left > 0) {
                $order = array_keys($amounts);
                usort($order, static function (int $x, int $y) use ($remainders): int {
                    return [$remainders[$y], $x] <=> [$remainders[$x], $y];
                });
                for ($k = 0; $k < $left; $k++) {
                    $discounts[$order[$k]]++;
                }
            }
        }

        $outLines = [];
        $totalSum = 0;
        $vatSum = 0;
        foreach ($this->lines as $i => $line) {
            $total = $amounts[$i] - $discounts[$i];
            $vat = self::vatOf($total, $this->vatRate);
            $outLines[] = [
                'name' => $line['name'],
                'qty' => $line['qty'],
                'unit_price' => $line['unit_price'],
                'amount' => $amounts[$i],
                'discount' => $discounts[$i],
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
        $negative = $kopecks < 0;
        $rub = (string) intdiv($kopecks, 100);
        $rub = ltrim($rub, '-');
        $kop = abs($kopecks % 100);

        $grouped = '';
        $len = strlen($rub);
        for ($i = 0; $i < $len; $i++) {
            if ($i > 0 && ($len - $i) % 3 === 0) {
                $grouped .= ' ';
            }
            $grouped .= $rub[$i];
        }

        return ($negative ? '-' : '') . $grouped . ',' . str_pad((string) $kop, 2, '0', STR_PAD_LEFT);
    }

    /** VAT included in $total, rounded half up to whole kopecks. */
    private static function vatOf(int $total, int $rate): int
    {
        if ($rate === 0 || $total === 0) {
            return 0;
        }
        $den = 100 + $rate;
        $num = $total * $rate;
        if ($num >= 0) {
            return intdiv(2 * $num + $den, 2 * $den);
        }
        return -intdiv(-2 * $num + $den, 2 * $den);
    }
}