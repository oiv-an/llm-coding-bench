<?php

declare(strict_types=1);

final class Invoice
{
    private int $vatRate;
    /** @var array<int,array{name:string,qty:int,unit_price:int}> */
    private array $lines = [];
    private int $discountTotal = 0;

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
        if ($name === '' || $qty < 1 || $unitPrice < 0) {
            throw new InvalidArgumentException('invalid line');
        }
        // merge if same name and same price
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
            throw new InvalidArgumentException('invalid discount');
        }
        $this->discountTotal += $amount;
    }

    public function totals(): array
    {
        // compute amounts
        $amounts = [];
        $subtotal = 0;
        foreach ($this->lines as $l) {
            $a = $l['qty'] * $l['unit_price'];
            $amounts[] = $a;
            $subtotal += $a;
        }
        $D = $this->discountTotal;
        if ($subtotal == 0) {
            $D = 0;
        } elseif ($D > $subtotal) {
            $D = $subtotal;
        }
        // distribute discount
        $discs = array_fill(0, count($this->lines), 0);
        if ($subtotal > 0 && $D > 0) {
            $remainders = [];
            $assigned = 0;
            foreach ($this->lines as $i => $l) {
                $a = $amounts[$i];
                $q = intdiv($D * $a, $subtotal);
                $discs[$i] = $q;
                $assigned += $q;
                $rem = ($D * $a) % $subtotal;
                $remainders[] = ['i' => $i, 'rem' => $rem];
            }
            $left = $D - $assigned;
            // sort by remainder desc, then original order asc
            // stable sort
            usort($remainders, function ($x, $y) {
                if ($x['rem'] === $y['rem']) {
                    return $x['i'] <=> $y['i'];
                }
                return $y['rem'] <=> $x['rem'];
            });
            $k = 0;
            while ($left > 0 && $k < count($remainders)) {
                $discs[$remainders[$k]['i']] += 1;
                $left--;
                $k++;
                if ($k >= count($remainders)) {
                    $k = 0;
                }
            }
        }

        $linesOut = [];
        $vatTotal = 0;
        $total = 0;
        foreach ($this->lines as $i => $l) {
            $amount = $amounts[$i];
            $disc = $discs[$i];
            $lineTotal = $amount - $disc;
            // vat = total * vatRate / (100+vatRate) ceil half up
            $vat = 0;
            if ($this->vatRate > 0) {
                $num = $lineTotal * $this->vatRate;
                $den = 100 + $this->vatRate;
                // round half up
                $vat = intdiv($num + intdiv($den, 2), $den); // approximate? need exact
            }
            // proper rounding half up for possibly .5
            if ($this->vatRate > 0) {
                $num = $lineTotal * $this->vatRate;
                $den = 100 + $this->vatRate;
                // ceil? half up
                // (num/den) rounding half up
                // use bc? integers; compute with remainder
                $q = intdiv($num, $den);
                $r = $num % $den;
                if (2 * $r >= $den) {
                    $q += 1;
                }
                $vat = $q;
            }
            $linesOut[] = [
                'name' => $l['name'],
                'qty' => $l['qty'],
                'unit_price' => $l['unit_price'],
                'amount' => $amount,
                'discount' => $disc,
                'total' => $lineTotal,
                'vat' => $vat,
            ];
            $vatTotal += $vat;
            $total += $lineTotal;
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
        $a = abs($kopecks);
        $rub = intdiv($a, 100);
        $kop = $a % 100;
        // format rub with spaces
        $s = number_format($rub, 0, '', ' ');
        // number_format uses spaces? default grouping sep param space yes but thousands sep ' '
        // Actually number_format($rub,0,'',' ') 
        $res = $s . ',' . sprintf('%02d', $kop);
        if ($neg) {
            $res = '-' . $res;
        }
        return $res;
    }
}