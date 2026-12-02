<?php

declare(strict_types=1);

require __DIR__ . '/Invoice.php';

function assertSame($expected, $actual, string $label): void
{
    if ($expected !== $actual) {
        fwrite(STDERR, "FAIL $label\nExpected: " . var_export($expected, true) . "\nActual: " . var_export($actual, true) . "\n");
        exit(1);
    }
}

$inv = new Invoice(20);
$inv->addLine('Кофе', 3, 15000);
$inv->addLine('Чай', 1, 10000);
$inv->addLine('Кофе', 1, 15000);
$inv->applyDiscount(1001);
$t = $inv->totals();
assertSame(70000, $t['subtotal'], 'subtotal');
assertSame(1001, $t['discount'], 'discount');
assertSame(68999, $t['total'], 'total');
assertSame(858, $t['lines'][0]['discount'], 'coffee discount');
assertSame(143, $t['lines'][1]['discount'], 'tea discount');
assertSame(60000, $t['lines'][0]['amount'], 'coffee amount');
assertSame(59142, $t['lines'][0]['total'], 'coffee total');
assertSame(9857, $t['lines'][1]['total'], 'tea total');
assertSame(9857, $t['lines'][0]['vat'], 'coffee vat');
assertSame(1643, $t['lines'][1]['vat'], 'tea vat');
assertSame(11500, $t['vat'], 'total vat');
assertSame('689,99', Invoice::formatMoney($t['total']), 'format total');

// Remainder distribution: earlier line wins ties.
$inv2 = new Invoice(0);
$inv2->addLine('A', 1, 1);
$inv2->addLine('B', 1, 1);
$inv2->applyDiscount(1);
$t2 = $inv2->totals();
assertSame(1, $t2['lines'][0]['discount'], 'tie first');
assertSame(0, $t2['lines'][1]['discount'], 'tie second');
assertSame(0, $t2['vat'], 'zero vat');

// Rounding VAT half up on a line.
$inv3 = new Invoice(20);
$inv3->addLine('X', 1, 30);
$t3 = $inv3->totals();
assertSame(5, $t3['lines'][0]['vat'], 'vat half up'); // 30*20/120 = 5

$inv4 = new Invoice(10);
$inv4->addLine('X', 1, 10);
assertSame(1, $inv4->totals()['lines'][0]['vat'], 'vat 10 half up'); // 10*10/110=.909 -> 1

// Discount capped at subtotal, applied before adding lines.
$inv5 = new Invoice();
$inv5->applyDiscount(500);
$inv5->applyDiscount(500);
$inv5->addLine('Y', 2, 300);
$t5 = $inv5->totals();
assertSame(600, $t5['discount'], 'discount cap');
assertSame(0, $t5['total'], 'zero total');

assertSame('0,00', Invoice::formatMoney(0), 'fmt 0');
assertSame('1 234 567,05', Invoice::formatMoney(123456705), 'fmt big');
assertSame('-1 000,00', Invoice::formatMoney(-100000), 'fmt negative');

// Same name, different price -> separate line.
$inv6 = new Invoice();
$inv6->addLine('  Кофе  ', 1, 100);
$inv6->addLine('Кофе', 1, 200);
assertSame(2, count($inv6->totals()['lines']), 'same name diff price');
assertSame('Кофе', $inv6->totals()['lines'][0]['name'], 'trimmed name');

foreach ([5, 7, 21, -1] as $bad) {
    try {
        new Invoice($bad);
        fwrite(STDERR, "FAIL vat constructor $bad\n");
        exit(1);
    } catch (InvalidArgumentException $e) {
    }
}
try {
    $inv6->addLine('  ', 1, 100);
    fwrite(STDERR, "FAIL empty name\n");
    exit(1);
} catch (InvalidArgumentException $e) {
}
try {
    $inv6->addLine('A', 0, 100);
    fwrite(STDERR, "FAIL qty\n");
    exit(1);
} catch (InvalidArgumentException $e) {
}
try {
    $inv6->applyDiscount(-1);
    fwrite(STDERR, "FAIL negative discount\n");
    exit(1);
} catch (InvalidArgumentException $e) {
}

echo "invoice checks passed\n";
