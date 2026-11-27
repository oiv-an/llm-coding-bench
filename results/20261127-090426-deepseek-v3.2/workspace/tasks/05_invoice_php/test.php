<?php

require 'Invoice.php';

$inv = new Invoice(20);
$inv->addLine('Кофе', 3, 15000);
$inv->addLine('Чай', 1, 10000);
$inv->addLine('Кофе', 1, 15000);   // объединится с первой строкой: qty = 4
$inv->applyDiscount(1001);
// subtotal = 70000, discount = 1001
// Кофе: 1001*60000/70000 = 858.0 → 858, остаток 0
// Чай:  1001*10000/70000 = 143.0 → 143, остаток 0
echo Invoice::formatMoney($inv->totals()['total']) . "\n";

// дополнительная проверка
$totals = $inv->totals();
echo 'subtotal: ' . $totals['subtotal'] . "\n";
echo 'discount: ' . $totals['discount'] . "\n";
echo 'total: ' . $totals['total'] . "\n";
echo 'vat: ' . $totals['vat'] . "\n";
print_r($totals['lines']);