<?php

declare(strict_types=1);

final class Invoice
{
    private int $vatRate;
    private array $lines = [];
    private int $accumDiscount = 0;
    private bool $closed = false;

    public function __construct(int $vatRate = 20)
    {
        if (!in_array($vatRate, [0, 10, 20], true)) {
            throw new InvalidArgumentException("Invalid VAT rate");
        }
        $this->vatRate = $vatRate;
    }

    public function addLine(string $name, int $qty, int $unitPrice): void
    {
        if ($qty < 1 || $unitPrice < 0) {
            throw new InvalidArgumentException("bad line");
        }
        $name = trim($name);
        if ($name === "") {
            throw new InvalidArgumentException("empty name");
        }
        foreach ($this->lines as &$line) {
            if ($line["name"] === $name && $line["unit_price"] === $unitPrice) {
                $line["qty"] += $qty;
                return;
            }
        }
        $this->lines[] = ["name" => $name, "qty" => $qty, "unit_price" => $unitPrice];
    }

    public function applyDiscount(int $amount): void
    {
        if ($amount < 0) {
            throw new InvalidArgumentException("bad discount");
        }
        $this->accumDiscount += $amount;
    }

    public function totals(): array
    {
        $subtotal = 0;
        foreach ($this->lines as $line) {
            $subtotal += $line["qty"] * $line["unit_price"];
        }
        $discount = min($this->accumDiscount, $subtotal);
        $discount = max(0, $discount);

        $discounts = [];
        $allocated = 0;
        if ($subtotal > 0) {
            $alloc = (float) ($discount * 100) / $subtotal;
            foreach ($this->lines as $line) {
                $amount = $line["qty"] * $line["unit_price"];
                $d = (int) floor((float) $discount * $amount / $subtotal);
                $discounts[] = $d;
                $allocated += $d;
            }
            $rest = $discount - $allocated;
            if ($rest > 0) {
                $order = [];
                foreach ($this->lines as $i => $line) {
                    $amount = $line["qty"] * $line["unit_price"];
                    $rem = (int) ((float) $discount * $amount % $subtotal);
                    $order[] = [$i, $rem];
                }
                usort($order, fn($a, $b) => $b[1] <=> $a[1]);
                for ($k = 0; $k < $rest && $k < count($order); $k++) {
                    $discounts[$order[$k][0]] += 1;
                }
            }
        }

        $lines_out = [];
        foreach ($this->lines as $i => $line) {
            $amount = $line["qty"] * $line["unit_price"];
            $lineDiscount = $discounts[$i] ?? 0;
            $total = $amount - $lineDiscount;
            $vat = (int) round(($total * $this->vatRate) / (100 + $this->vatRate));
            $lines_out[] = [
                "name" => $line["name"],
                "qty" => $line["qty"],
                "unit_price" => $line["unit_price"],
                "amount" => $amount,
                "discount" => $lineDiscount,
                "total" => $total,
                "vat" => $vat,
            ];
        }
        $total = $subtotal - $discount;
        $vatTotal = 0;
        foreach ($lines_out as $l) {
            $vatTotal += $l["vat"];
        }
        return [
            "lines" => $lines_out,
            "subtotal" => $subtotal,
            "discount" => $discount,
            "total" => $total,
            "vat" => $vatTotal,
        ];
    }

    public static function formatMoney(int $kopecks): string
    {
        $sign = $kopecks < 0 ? "-" : "";
        $kopecks = abs($kopecks);
        $rub = intdiv($kopecks, 100);
        $kop = $kopecks % 100;
        $rubStr = number_format($rub, 0, ".", " ");
        return $sign . $rubStr . "," . str_pad((string) $kop, 2, "0", STR_PAD_LEFT);
    }
}
