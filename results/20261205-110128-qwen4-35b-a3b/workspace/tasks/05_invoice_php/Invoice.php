<?php

declare(strict_types=1);

final class Invoice
{
    private int $vatRate;

    /** @var list<array{name: string, qty: int, unitPrice: int}> */
    private array $lines = [];

    private int $discountAccumulated = 0;

    public function __construct(int $vatRate = 20)
    {
        if (!in_array($vatRate, [0, 10, 20], true)) {
            throw new InvalidArgumentException('VAT rate must be 0, 10 or 20');
        }
        $this->vatRate = $vatRate;
    }

    public function addLine(string $name, int $qty, int $unitPrice): void
    {
        if ($qty < 1) {
            throw new InvalidArgumentException('qty must be >= 1');
        }
        if ($unitPrice < 0) {
            throw new InvalidArgumentException('unitPrice must be >= 0');
        }
        $name = trim($name);
        if ($name === '') {
            throw new InvalidArgumentException('name must not be empty');
        }

        foreach ($this->lines as &$line) {
            // Same name (case-insensitive after trim) and same price -> merge.
            if (
                mb_strtolower($line['name']) === mb_strtolower($name)
                && $line['unitPrice'] === $unitPrice
            ) {
                $line['qty'] += $qty;
                return;
            }
        }

        $this->lines[] = ['name' => $name, 'qty' => $qty, 'unitPrice' => $unitPrice];
    }

    public function applyDiscount(int $amount): void
    {
        if ($amount < 0) {
            throw new InvalidArgumentException('discount must be >= 0');
        }
        $this->discountAccumulated += $amount;
    }

    /** @return array{lines: list<array<string,int|string>>, subtotal: int, discount: int, total: int, vat: int} */
    public function totals(): array
    {
        // amounts must fit in int on 64-bit PHP; use floats only for the VAT ratio.
        $subtotal = 0;
        foreach ($this->lines as $line) {
            $subtotal += $line['qty'] * $line['unitPrice'];
        }

        $discountTotal = min($this->discountAccumulated, $subtotal);
        if ($subtotal === 0) {
            $discountTotal = 0;
        }

        // Distribute discount proportionally: floor share + largest remainders.
        $lineDiscounts = [];
        $remainders = [];
        $distributed = 0;
        foreach ($this->lines as $i => $line) {
            if ($subtotal === 0 || $discountTotal === 0) {
                $lineDiscounts[$i] = 0;
                $remainders[$i] = 0;
                continue;
            }
            $numerator = $discountTotal * ($line['qty'] * $line['unitPrice']);
            $floorShare = intdiv($numerator, $subtotal);
            $lineDiscounts[$i] = $floorShare;
            $remainders[$i] = $numerator - $floorShare * $subtotal; // (D*amount) mod subtotal
            $distributed += $floorShare;
        }

        $leftover = $discountTotal - $distributed;
        if ($leftover > 0) {
            // Give one kopek each to lines with the largest remainder,
            // ties broken by insertion order. usort keeps stable ordering for equal keys in PHP >= 8.0? 
            // Safer: sort indices explicitly by (remainder desc, index asc).
            $indices = array_keys($remainders);
            usort($indices, function ($a, $b) use ($remainders): int {
                if ($remainders[$a] !== $remainders[$b]) {
                    return $remainders[$b] <=> $remainders[$a]; // bigger remainder first
                }
                return $a <=> $b; // earlier line wins ties
            });
            foreach ($indices as $i) {
                if ($leftover === 0) {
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
            $amount = $line['qty'] * $line['unitPrice'];
            $lineTotal = $amount - $lineDiscounts[$i];
            // Prices include VAT: vat = total * rate / (100 + rate), rounded half up.
            $vat = intdiv(
                $lineTotal * $this->vatRate * 2 + (100 + $this->vatRate),
                2 * (100 + $this->vatRate)
            );
            $outLines[] = [
                'name' => $line['name'],
                'qty' => $line['qty'],
                'unit_price' => $line['unitPrice'],
                'amount' => $amount,
                'discount' => $lineDiscounts[$i],
                'total' => $lineTotal,
                'vat' => $vat,
            ];
            $total += $lineTotal;
            $vatTotal += $vat;
        }

        return [
            'lines' => $outLines,
            'subtotal' => $subtotal,
            'discount' => $discountTotal,
            'total' => $total,
            'vat' => $vatTotal,
        ];
    }

    public static function formatMoney(int $kopecks): string
    {
        $negative = $kopecks < 0;
        $abs = abs($kopecks);
        $rubles = intdiv($abs, 100);
        $cents = $abs % 100;

        // Group ruble digits with U+0020 thousand separators (built manually:
        // locale-independent).
        $s = str_split((string) $rubles);
        $chunks = array_chunk(array_reverse($s), 3);
        $groups = [];
        foreach ($chunks as $chunk) {
            $groups[] = implode('', array_reverse($chunk));
        }
        $formatted = implode(' ', array_reverse($groups));

        return sprintf('%s%s,%02d', $negative ? '-' : '', $formatted, $cents);
    }
}