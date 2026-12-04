<?php
require 'Invoice.php';

$inv = new Invoice(20);
$inv->addLine('Кофе', 3, 15000);
$inv->addLine('Чай', 1, 10000);
$inv->addLine('Кофе', 1, 15000);   // Should merge with first: qty = 4
echo "Lines count: " . count($inv->totals()['lines']) . "\n";

$totals = $inv->totals();
foreach ($totals['lines'] as &$line) {
    echo "{$line['name']}: amount={$line['amount']} disc={$line['discount']} total={$line['total']} vat={$line['vat']}\n";
}

echo "\nSubtotal: {$totals['subtotal']}\n";
echo "Discount: {$totals['discount']}\n";
echo "Total: {$totals['total']}\n";
echo "VAT: {$totals['vat']}\n\n";

// Test discount distribution.
$inv2 = new Invoice(0);  // No VAT for simpler testing.
$inv2->addLine('Item1', 6, 10000);     // amount = 60000
$inv2->addLine('Item2', 4, 5000);      // amount = 20000 → subtotal = 80000
echo "Subtotal before disc: {$inv2->totals()['subtotal']}\n";

$inv2->applyDiscount(1001);             // D = min(1001, 80000) = 1001
$tots = $inv2->totals();
foreach ($tots['lines'] as &$line) {
    echo "Disc portion {$line['name']}: {$line['discount']}\n";
}
echo "Total disc: {$tots['discount']}, Total: {$tots['total']}\n\n";

// Format money test.
echo Invoice::formatMoney(123456789); // should be 1 234 567,89 with space separator
echo "\n" . Invoice::formatMoney(-1000) . "\n";       // -10,00 (minus at start!)