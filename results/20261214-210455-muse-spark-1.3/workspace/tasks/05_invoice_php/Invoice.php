<?php

declare(strict_types=1);

final class Invoice
{
    private int $vatRate = 20;
    /** @var list<array{name:string, qty:int, unit_price:int, amount:int}> */
    private array $lines = [];
    private int $discount = 0;

    public function __construct(int $vatRate = 20)
    {
        if (!in_array($vatRate, [0, 10, 20], true)) {
            throw new InvalidArgumentException("bad vat rate");
        }
        $this->vatRate = $vatRate;
    }

    public function addLine(string $name, int $qty, int $unitPrice): void
    {
        $name = trim($name);
        if ($name === "") {
            throw new InvalidArgumentException("empty name");
        }
        if ($qty < 1 || $unitPrice < 0) {
            throw new InvalidArgumentException("bad qty or price");
        }
        foreach ($this->lines as &$line) {
            if ($line["name"] === $name && $line["unit_price"] === $unitPrice) {
                $line["qty"] += $qty;
                $line["amount"] = $line["qty"] * $line["unit_price"];
                unset($line);
                return;
            }
        }
        unset($line);
        $amount = $qty * $unitPrice;
        $this->lines[] = [
            "name" => $name,
            "qty" => $qty,
            "unit_price" => $unitPrice,
            "amount" => $amount,
        ];
    }

    public function applyDiscount(int $amount): void
    {
        if ($amount < 0) {
            throw new InvalidArgumentException("negative discount");
        }
        $this->discount += $amount;
    }

    public function totals(): array
    {
        $subtotal = 0;
        foreach ($this->lines as $line) {
            $subtotal += $line["amount"];
        }
        $D = ($subtotal === 0) ? 0 : min($this->discount, $subtotal);

        // distribute discount proportionally
        $lineDiscounts = [];
        $totalLines = count($this->lines);
        if ($D === 0 || $subtotal === 0) {
            for ($i = 0; $i < $totalLines; $i++) {
                $lineDiscounts[$i] = 0;
            }
        } else {
            $remaining = $D;
            for ($i = 0; $i < $totalLines; $i++) {
                $lineDiscounts[$i] = (int) floor($D * $this->lines[$i]["amount"] / $subtotal);
            }
            $used = array_sum($lineDiscounts);
            $left = $D - $used;
            // remainders
            $remainders = [];
            for ($i = 0; $i < $totalLines; $i++) {
                $remainders[$i] = ($D * $this->lines[$i]["amount"]) % $subtotal;
            }
            $order = array_keys($this->lines);
            usort($order, function ($a, $b) use ($remainders) {
                if ($remainders[$a] !== $remainders[$b]) {
                    return $remainders[$b] <=> $remainders[$a];
                }
                return $a <=> $b;
            });
            $k = 0;
            while ($left > 0 && $k < count($order)) {
                $lineDiscounts[$order[$k]] += 1;
                $left--;
                $k++;
            }
        }

        $vatTotal = 0;
        $total = 0;
        $outLines = [];
        foreach ($this->lines as $i => $line) {
            $disc = $lineDiscounts[$i] ?? 0;
            $lineTotal = $line["amount"] - $disc;
            $num = $lineTotal * $this->vatRate;
            $den = 100 + $this->vatRate;
            // round half up using integer arithmetic
            $vat = intdiv(2 * $num + $den, 2 * $den);
            $vatTotal += $vat;
            $total += $lineTotal;
            $outLines[] = [
                "name" => $line["name"],
                "qty" => $line["qty"],
                "unit_price" => $line["unit_price"],
                "amount" => $line["amount"],
                "discount" => $disc,
                "total" => $lineTotal,
                "vat" => $vat,
            ];
        }

        return [
            "lines" => $outLines,
            "subtotal" => $subtotal,
            "discount" => $D,
            "total" => $total,
            "vat" => $vatTotal,
        ];
    }

    public static function formatMoney(int $kopecks): string
    {
        $neg = $kopecks < 0;
        $k = abs($kopecks);
        $rub = (int) ($k / 100);
        $kop = $k % 100;
        $rubStr = number_format($rub, 0, "", " ");
        $money = $rubStr . "," . str_pad((string) $kop, 2, "0", STR_PAD_LEFT);
        if ($neg) {
            $money = "-" . $money;
        }
        return $money;
    }
}

function round_half_up(float $v): float
{
    if ($v >= 0) {
        return floor($v + 0.5);
    }
    return ceil($v - 0.5);
}
