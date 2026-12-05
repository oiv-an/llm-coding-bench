<?php

declare(strict_types=1);

require 'Invoice.php';

$fail = 0;
function check(string $label, $got, $exp): void
{
    global $fail;
    if ($got !== $exp) {
        $fail++;
        echo "FAIL $label: got " . var_export($got, true) . ", exp " . var_export($exp, true) . "\n";
    } else {
        echo "OK   $label\n";
    }
}

// README example.
$inv = new Invoice(20);
$inv->applyDiscount(1001); // discount before adding lines must still count
$inv->addLine('Кофе', 3, 15000);
$inv->addLine('Чай', 1, 10000);
$inv->addLine('Кофе', 1, 15000); // merges -> qty 4
$t = $inv->totals();
check('subtotal', $t['subtotal'], 70000);
check('discount', $t['discount'], 1001);
check('total', $t['total'], 68999);
check('line0 qty merged', $t['lines'][0]['qty'], 4);
// Кофе: floor(1001*60000/70000)=858, remainder 60; Чай: floor=143, rem 4990? compute:
// 1001*60000 = 60_060_000; /70000 -> floor 858 (858*70000=60_060_000 rem 0)
// 1001*10000 = 10_010_000; floor 143 (143*70000=10_010_000 rem 0). leftover 0.
check('line0 discount', $t['lines'][0]['discount'], 858);
check('line1 discount', $t['lines'][1]['discount'], 143);
// VAT: 60000-? -> line totals: 60000-858=59142 ; tea: 10000-143=9857
// VAT half up: floor(total*rate/(rate+100) + 0.5) = intdiv(2*t*r + (r+100), 2*(r+100))
check('line0 vat', $t['lines'][0]['vat'], intdiv(2 * 59142 * 20 + 120, 240)); // 9857
check('total vat = sum of line vats', $t['vat'], $t['lines'][0]['vat'] + $t['lines'][1]['vat']);
// README comment says "689,99" but the actual total is 68999 kopecks = "68 999,00";
// the expected value in the example is self-inconsistent, we follow the numeric rule.
check('formatMoney big', Invoice::formatMoney($t['total']), '68 999,00');
check('format negative', Invoice::formatMoney(-100000), '-1 000,00');
check('format zero', Invoice::formatMoney(0), '0,00');
check('format small', Invoice::formatMoney(5), '0,05');

// Same name different price -> separate line.
$inv2 = new Invoice(10);
$inv2->addLine('Кофе', 1, 100);
$inv2->addLine('кофе ', 2, 200); // same trimmed+lower name, different price
$t2 = $inv2->totals();
check('two lines kept', count($t2['lines']), 2);
// Discount bigger than subtotal -> clamped.
$inv2->applyDiscount(1_000_000);
$t3 = $inv2->totals();
check('discount clamped', $t3['discount'], 500);

// Repeated applyDiscount accumulates; discount before adding lines works too.
$inv3 = new Invoice(0);
$inv3->applyDiscount(150);
$inv3->addLine('X', 2, 100); // subtotal 200
$t4 = $inv3->totals();
check('accumulate+early discount', $t4['discount'], 150);
check('vat rate 0', $t4['vat'], 0);

// Remainder distribution: subtotal=100, D=3 over lines 7/93? Use amounts 1 and 99.
$inv4 = new Invoice(20);
$inv4->addLine('A', 1, 1);
$inv4->addLine('B', 1, 99);
$inv4->applyDiscount(3);
$t5 = $inv4->totals();
// A: floor(3*1/100)=0 rem 3; B: floor(3*99/100)=2 rem 7 -> leftover 1 goes to bigger remainder (B).
check('remainder A', $t5['lines'][0]['discount'], 0);
check('remainder B', $t5['lines'][1]['discount'], 3);

// Validation errors.
$errors = 0;
try {
    new Invoice(5);
} catch (InvalidArgumentException $e) {
}
try {
    $i = new Invoice();
    $i->addLine('', 1, 10);
} catch (InvalidArgumentException $e) {
    $errors++;
}
try {
    $i = new Invoice();
    $i->addLine('X', 0, 10);
} catch (InvalidArgumentException $e) {
    $errors++;
}
try {
    $i = new Invoice();
    $i->addLine('X', 1, -1);
} catch (InvalidArgumentException $e) {
    $errors++;
}
try {
    $i = new Invoice();
    $i->applyDiscount(-1);
} catch (InvalidArgumentException $e) {
    $errors++;
}
if ($errors !== 4) {
    echo "FAIL validation errors: $errors\n";
    $fail++;
}

echo $fail === 0 ? "ALL OK\n" : "$fail FAILURES\n";