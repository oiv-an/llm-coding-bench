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
            throw new InvalidArgumentException('bad vat rate');
        }
        $this->vatRate = $vatRate;
    }

    public function addLine(string $name, int $qty, int $unitPrice): void
    {
        $name = trim($name);
        if ($name === '' || $qty < 1 || $unitPrice < 0) {
            throw new InvalidArgumentException('bad line');
        }
        foreach ($this->lines as $i => $l) {
            if ($l['name'] === $name && $l['unit_price'] === $unitPrice) {
                $this->lines[$i]['qty'] += $qty;
                return;
            }
        }
        $this->lines[] = ['name' => $name, 'qty' => $qty, 'unit_price' => $unitPrice];
    }

    public function applyDiscount(int $amount): void
    {
        if ($amount < 0) {
            throw new InvalidArgumentException('bad discount');
        }
        $this->discount += $amount;
    }

    public function totals(): array
    {
        $amounts = [];
        $subtotal = 0;
        foreach ($this->lines as $l) {
            $a = $l['qty'] * $l['unit_price'];
            $amounts[] = $a;
            $subtotal += $a;
        }
        $d = $subtotal === 0 ? 0 : min($this->discount, $subtotal);
        $disc = [];
        $rem = [];
        $given = 0;
        foreach ($amounts as $i => $a) {
            if ($subtotal === 0) {
                $disc[$i] = 0;
                $rem[$i] = 0;
                continue;
            }
            $disc[$i] = intdiv($d * $a, $subtotal);
            $rem[$i] = ($d * $a) % $subtotal;
            $given += $disc[$i];
        }
        $left = $d - $given;
        if ($left > 0) {
            $order = array_keys($amounts);
            usort($order, fn($x, $y) => $rem[$y] <=> $rem[$x] ?: $x <=> $y);
            for ($k = 0; $k < $left; $k++) {
                $disc[$order[$k]]++;
            }
        }
        $out = [];
        $totalSum = 0;
        $vatSum = 0;
        foreach ($this->lines as $i => $l) {
            $total = $amounts[$i] - $disc[$i];
            $num = $total * $this->vatRate;
            $den = 100 + $this->vatRate;
            $vat = intdiv(2 * $num + $den, 2 * $den);
            $out[] = [
                'name' => $l['name'],
                'qty' => $l['qty'],
                'unit_price' => $l['unit_price'],
                'amount' => $amounts[$i],
                'discount' => $disc[$i],
                'total' => $total,
                'vat' => $vat,
            ];
            $totalSum += $total;
            $vatSum += $vat;
        }
        return [
            'lines' => $out,
            'subtotal' => $subtotal,
            'discount' => $d,
            'total' => $totalSum,
            'vat' => $vatSum,
        ];
    }

    public static function formatMoney(int $kopecks): string
    {
        $neg = $kopecks < 0;
        $abs = $neg ? -$kopecks : $kopecks;
        $rub = intdiv($abs, 100);
        $kop = $abs % 100;
        return ($neg ? '-' : '') . number_format($rub, 0, '', ' ') . ',' . sprintf('%02d', $kop);
    }
}
