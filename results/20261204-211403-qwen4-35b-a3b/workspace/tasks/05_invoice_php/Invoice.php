<?php

declare(strict_types=1);

/** Task 05 — Invoice with discount, VAT and kopeck distribution. */
final class Invoice
{
    private int $vatRate;

    /** @var list<array{name: string, qty: int, unitPrice: int}> */
    private array $lines = [];

    private int $discountAccumulated = 0;

    public function __construct(int $vatRate = 20)
    {
        if (!in_array($vatRate, [0, 10, 20], true)) {
            throw new InvalidArgumentException("Invalid VAT rate: {$vatRate}");
        }
        $this->vatRate = $vatRate;
    }

    public function addLine(string $name, int $qty, int $unitPrice): void
    {
        if ($qty < 1) {
            throw new InvalidArgumentException("Quantity must be >= 1");
        }
        if ($unitPrice < 0) {
            throw new InvalidArgumentException("Unit price cannot be negative");
        }

        $trimmedName = trim($name);
        if ($trimmedName === '') {
            throw new InvalidArgumentException("Line name is empty after trimming");
        }

        // Merge with an existing line having the same (case-sensitive) name and unitPrice.
        foreach ($this->lines as &$line) {
            if ($line['name'] === $trimmedName && $line['unitPrice'] === $unitPrice) {
                $line['qty'] += $qty;
                return;
            }
        }
        unset($line);

        $this->lines[] = ['name' => $trimmedName, 'qty' => $qty, 'unitPrice' => $unitPrice];
    }

    public function applyDiscount(int $amount): void
    {
        if ($amount < 0) {
            throw new InvalidArgumentException("Discount amount must be >= 0");
        }
        $this->discountAccumulated += $amount;
    }

    /**
     * @return array{
     *     lines: list<array{name: string, qty: int, unit_price: int, amount: int, discount: int, total: int, vat: int}>,
     *     subtotal: int,
     *     discount: int,
     *     total: int,
     *     vat: int
     * }
     */
    public function totals(): array
    {
        $subtotal = 0;
        foreach ($this->lines as $line) {
            $subtotal += $line['qty'] * $line['unitPrice'];
        }

        // Accumulated discount, capped at the subtotal.
        $discountTotal = min($this->discountAccumulated, $subtotal);
        if ($subtotal === 0) {
            $discountTotal = 0;
        }

        // Distribute the discount proportionally: floor share first, then remaining
        // kopecks one-by-one to lines with the largest remainder (ties -> earlier line).
        $lineDiscounts = array_fill(0, count($this->lines), 0);
        $remainders = [];

        if ($discountTotal > 0 && $subtotal > 0) {
            foreach ($this->lines as $i => $line) {
                $amount = $line['qty'] * $line['unitPrice'];
                $numerator = $discountTotal * $amount;   // exact integer arithmetic (no floats)
                $share = intdiv($numerator, $subtotal);
                $lineDiscounts[$i] = $share;
                $remainders[$i] = [$numerator % $subtotal, $i];  // remainder, insertion order
            }

            $distributed = array_sum($lineDiscounts);
            $leftover = $discountTotal - $distributed;

            // Sort by remainder descending, index ascending for ties (usort is stable in PHP >= 8.0).
            usort($remainders, function ($a, $b) {
                if ($a[0] === $b[0]) {
                    return $a[1] <=> $b[1];
                }
                return $b[0] <=> $a[0];  // bigger remainder first
            });

            foreach ($remainders as [$rem, $idx]) {
                if ($leftover === 0) {
                    break;
                }
                $lineDiscounts[$idx]++;
                $leftover--;
            }
        }

        $resultLines = [];
        $totalAmount = 0;
        $vatTotal = 0;

        foreach ($this->lines as $i => $line) {
            $amount = $line['qty'] * $line['unitPrice'];
            $discount = $lineDiscounts[$i];
            $total = $amount - $discount;

            // VAT is included in prices: vat = total * rate / (100 + rate), rounded half up.
            $vat = intdiv($total * $this->vatRate * 2 + (100 + $this->vatRate), 2 * (100 + $this->vatRate));

            // Cross-check: round(total*rate/(100+rate)) half-up via exact integer math.
            $num = $total * $this->vatRate;
            $den = 100 + $this->vatRate;
            $vatHalfUp = intdiv($num, $den) + (($num - ($num / $den) * $den >= $den / 2) ? 1 : 0);
            // Simpler exact half-up: (2*num + den) // (2*den) for non-negative values.
            $vatHalfUp = intdiv(2 * $num + $den, 2 * $den);

            $resultLines[] = [
                'name' => $line['name'],
                'qty' => $line['qty'],
                'unit_price' => $line['unitPrice'],
                'amount' => $amount,
                'discount' => $discount,
                'total' => $total,
                'vat' => $vatHalfUp,
            ];

            $totalAmount += $total;
            $vatTotal += $vatHalfUp;
        }

        return [
            'lines' => $resultLines,
            'subtotal' => $subtotal,
            'discount' => $discountTotal,
            'total' => $totalAmount,
            'vat' => $vatTotal,
        ];
    }

    public static function formatMoney(int $kopecks): string
    {
        $negative = $kopecks < 0;
        $abs = $negative ? -$kopecks : $kopecks;

        $rubles = intdiv($abs, 100);
        $cents = $abs % 100;

        // Rubles with a single-space thousand separator.
        $rublesStr = strrev((string)$rubles);
        $grouped = preg_replace('/(\d{3})(?=\d)/', '$1 ', $rublesStr, -1, $count);
        if ($grouped === null) {
            throw new RuntimeException('formatMoney: grouping failed');
        }

        return sprintf('%s%s,%02d', $negative ? '-' : '', strrev($grouped), $cents);
    }
}