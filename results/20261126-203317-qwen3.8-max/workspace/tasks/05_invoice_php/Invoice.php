<?php

declare(strict_types=1);

final class Invoice
{
    private int $vatRate;
    private array $lines = [];
    private int $discountAcc = 0;

    public function __construct(int $vatRate = 20)
    {
        if (!in_array($vatRate, [0, 10, 20], true)) {
            throw new InvalidArgumentException('invalid vat rate');
        }
        $this->vatRate = $vatRate;
    }

    public function addLine(string $name, int $qty, int $unitPrice): void
    {
        $name = trim($name);
        if ($name === '') {
            throw new InvalidArgumentException('empty name');
        }
        if ($qty < 1) {
            throw new InvalidArgumentException('qty');
        }
        if ($unitPrice < 0) {
            throw new InvalidArgumentException('price');
        }
        $amount = $qty * $unitPrice;
        foreach ($this->lines as $i => $l) {
            if ($l['name'] === $name && $l['unit_price'] === $unitPrice) {
                $this->lines[$i]['qty'] += $qty;
                $this->lines[$i]['amount'] = $this->lines[$i]['qty'] * $unitPrice;
                return;
            }
        }
        $this->lines[] = ['name' => $name, 'qty' => $qty, 'unit_price' => $unitPrice, 'amount' => $amount];
    }

    public function applyDiscount(int $amount): void
    {
        if ($amount < 0) {
            throw new InvalidArgumentException('discount');
        }
        $this->discountAcc += $amount;
    }

    public function totals(): array
    {
        $subtotal = 0;
        foreach ($this->lines as $l) {
            $subtotal += $l['amount'];
        }
        $D = $this->discountAcc;
        if ($subtotal === 0) {
            $D = 0;
        } elseif ($D > $subtotal) {
            $D = $subtotal;
        }

        $lineDiscounts = array_fill(0, count($this->lines), 0);
        if ($subtotal > 0 && $D > 0) {
            $remainders = [];
            $baseSum = 0;
            foreach ($this->lines as $i => $l) {
                $amt = $l['amount'];
                $q = intdiv($D * $amt, $subtotal);
                $lineDiscounts[$i] = $q;
                $baseSum += $q;
                $rem = ($D * $amt) % $subtotal;
                $remainders[$i] = $rem;
            }
            $left = $D - $baseSum;
            $order = array_keys($this->lines);
            usort($order, function ($a, $b) use ($remainders) {
                if ($remainders[$a] === $remainders[$b]) {
                    return $a <=> $b;
                }
                return $remainders[$b] <=> $remainders[$a];
            });
            for ($k = 0; $k < $left; $k++) {
                $idx = $order[$k % count($order)];
                $lineDiscounts[$idx] += 1;
            }
        }

        $linesOut = [];
        $total = 0;
        $vatTotal = 0;
        foreach ($this->lines as $i => $l) {
            $ld = $lineDiscounts[$i];
            $lineTotal = $l['amount'] - $ld;
            if ($this->vatRate === 0 || $lineTotal === 0) {
                $vat = 0;
            } else {
                $num = $lineTotal * $this->vatRate;
                $den = 100 + $this->vatRate;
                $vat = intdiv($num * 2 + $den, $den * 2);
                // wait intdiv(floor((2num+den)/(2den))) = floor(num/den + 0.5) yes
            }
            $total += $lineTotal;
            $vatTotal += $vat;
            $linesOut[] = [
                'name' => $l['name'],
                'qty' => $l['qty'],
                'unit_price' => $l['unit_price'],
                'amount' => $l['amount'],
                'discount' => $ld,
                'total' => $lineTotal,
                'vat' => $vat,
            ];
        }

        return [
            'lines' => $linesOut,
            'subtotal' => $subtotal,
            'discount' => $D,
            'total' => $total,
            'vat' => $vatTotal,
        ];
    }

    public static function formatMoney(int $kopecks): string
    {
        $neg = $kopecks < 0;
        $abs = abs($kopecks);
        $rub = intdiv($abs, 100);
        $kop = $abs % 100;
        $s = number_format($rub, 0, '', ' ');
        $res = $s . ',' . str_pad((string) $kop, 2, '0', STR_PAD_LEFT);
        if ($neg) {
            $res = '-' . $res;
        }
        return $res;
    }
}