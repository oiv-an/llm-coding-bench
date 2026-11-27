<?php
require 'Invoice.php';

$inv = new Invoice(20);
$inv->addLine('Кофе', 3, 15000);
$inv->addLine('Чай', 1, 10000);
$inv->addLine('Кофе', 1, 15000); // объединится
$inv->applyDiscount(1001);

$totals = $inv->totals();
print_r($totals);

echo Invoice::formatMoney($totals['total']);