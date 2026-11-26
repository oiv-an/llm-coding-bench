<?php
require __DIR__ . "/Invoice.php";

$inv = new Invoice(20);
$inv->addLine("Кофе", 3, 15000);
$inv->addLine("Чай", 1, 10000);
$inv->addLine("Кофе", 1, 15000);
$inv->applyDiscount(1001);
$t = $inv->totals();
echo Invoice::formatMoney($t["total"]) . "\n";
print_r($t);

$inv2 = new Invoice(10);
$inv2->addLine("A", 1, 100);
$inv2->addLine("B", 1, 100);
$inv2->applyDiscount(1);
$t2 = $inv2->totals();
echo Invoice::formatMoney($t2["total"]) . "\n";
print_r($t2);

echo Invoice::formatMoney(0) . "\n";
echo Invoice::formatMoney(-1000) . "\n";
echo Invoice::formatMoney(1234567) . "\n";
