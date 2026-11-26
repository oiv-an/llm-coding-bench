<?php

declare(strict_types=1);

final class Invoice
{
    private const ALLOWED_VAT_RATES = [0, 10, 20];

    private int $vatRate;

    /** @var list<array{name: string, qty: int, unit_price: int}> */
    private array $lines = [];

    /** @var array<string, int> */
    private array $lineIndexByKey = [];

    private int $discount = 0;

    public function __construct(int $vatRate = 20)
    {
        if (!in_array($vatRate, self::ALLOWED_VAT_RATES, true)) {
            throw new InvalidArgumentException("Invalid VAT rate: {$vatRate}");
        }
        $this->vatRate = $vatRate;
    }

    public function addLine(string $name, int $qty, int $unitPrice): void
    {
        $trimmed = trim($name);
        if ($trimmed === '') {
            throw new InvalidArgumentException('Line name must not be empty');
        }
        if ($qty < 1) {
            throw new InvalidArgumentException('Quantity must be at least 1');
        }
        if ($unitPrice < 0) {
            throw new InvalidArgumentException('Unit price must be non-negative');
        }

        $key = strlen($trimmed) . ':' . $trimmed . ':' . $unitPrice;
        if (isset($this->lineIndexByKey[$key])) {
            $idx = $this->lineIndexByKey[$key];
            $this->lines[$idx]['qty'] += $qty;
            return;
        }

        $this->lineIndexByKey[$key] = count($this->lines);
        $this->lines[] = [
            'name' => $trimmed,
            'qty' => $qty,
            'unit_price' => $unitPrice,
        ];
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
        foreach ($this->lines as $i => $line) {
            $amount = $line['qty'] * $line['unit_price'];
            $amounts[$i] = $amount;
            $subtotal += $amount;
        }

        $effectiveDiscount = $subtotal === 0 ? 0 : min($this->discount, $subtotal);

        $lineDiscounts = [];
        $remainders = [];
        $distributed = 0;

        if ($subtotal > 0 && $effectiveDiscount > 0) {
            foreach ($amounts as $i => $amount) {
                [$base, $rem] = self::mulDivMod($effectiveDiscount, $amount, $subtotal);
                $lineDiscounts[$i] = $base;
                $remainders[$i] = $rem;
                $distributed += $base;
            }

            $leftover = $effectiveDiscount - $distributed;
            if ($leftover > 0) {
                $indices = array_keys($this->lines);
                usort($indices, static function (int $a, int $b) use ($remainders): int {
                    $cmp = $remainders[$b] <=> $remainders[$a];
                    return $cmp !== 0 ? $cmp : ($a <=> $b);
                });
                for ($k = 0; $k < $leftover; $k++) {
                    $lineDiscounts[$indices[$k]]++;
                }
            }
        } else {
            foreach ($amounts as $i => $_) {
                $lineDiscounts[$i] = 0;
            }
        }

        $resultLines = [];
        $totalVat = 0;

        foreach ($this->lines as $i => $line) {
            $amount = $amounts[$i];
            $disc = $lineDiscounts[$i];
            $lineTotal = $amount - $disc;
            $lineVat = self::calculateVat($lineTotal, $this->vatRate);
            $totalVat += $lineVat;

            $resultLines[] = [
                'name' => $line['name'],
                'qty' => $line['qty'],
                'unit_price' => $line['unit_price'],
                'amount' => $amount,
                'discount' => $disc,
                'total' => $lineTotal,
                'vat' => $lineVat,
            ];
        }

        return [
            'lines' => $resultLines,
            'subtotal' => $subtotal,
            'discount' => $effectiveDiscount,
            'total' => $subtotal - $effectiveDiscount,
            'vat' => $totalVat,
        ];
    }

    public static function formatMoney(int $kopecks): string
    {
        $negative = $kopecks < 0;
        $rub = intdiv($kopecks, 100);
        $kop = $kopecks % 100;
        if ($negative) {
            $rub = -$rub;
            $kop = -$kop;
        }

        $rubStr = (string) $rub;
        $len = strlen($rubStr);
        $parts = [];
        for ($i = $len; $i > 0; $i -= 3) {
            $start = max(0, $i - 3);
            $parts[] = substr($rubStr, $start, $i - $start);
        }
        $formattedRub = implode(' ', array_reverse($parts));

        return ($negative ? '-' : '')
            . $formattedRub
            . ','
            . str_pad((string) $kop, 2, '0', STR_PAD_LEFT);
    }

    private static function calculateVat(int $total, int $vatRate): int
    {
        if ($vatRate === 0 || $total === 0) {
            return 0;
        }
        $den = 100 + $vatRate;
        [$q, $r] = self::mulDivMod($total, $vatRate, $den);
        if ($r * 2 >= $den) {
            $q++;
        }
        return $q;
    }

    /**
     * Exact integer floor((a * b) / m) and (a * b) % m for non-negative integers a, b and m > 0.
     *
     * @return array{0: int, 1: int}
     */
    private static function mulDivMod(int $a, int $b, int $m): array
    {
        if ($a === 0 || $b === 0) {
            return [0, 0];
        }
        if ($a <= intdiv(PHP_INT_MAX, $b)) {
            $prod = $a * $b;
            return [intdiv($prod, $m), $prod % $m];
        }

        $q = 0;
        $r = 0;
        $bDiv = intdiv($b, $m);
        $bMod = $b % $m;

        for ($bit = 62; $bit >= 0; $bit--) {
            $q <<= 1;
            if ($r >= $m - $r) {
                $r = $r - ($m - $r);
                $q++;
            } else {
                $r += $r;
            }

            if ((($a >> $bit) & 1) === 1) {
                $q += $bDiv;
                if ($r >= $m - $bMod) {
                    $r = $r - ($m - $bMod);
                    $q++;
                } else {
                    $r += $bMod;
                }
            }
        }

        return [$q, $r];
    }
}