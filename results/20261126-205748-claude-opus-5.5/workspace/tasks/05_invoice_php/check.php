<?php

declare(strict_types=1);

require __DIR__ . '/Invoice.php';

$fail = 0;
function eq($got, $exp, string $label): void
{
    global $fail;
    if ($got !== $exp) {
        $fail++;
        echo "FAIL {$label}: got " . var_export($got, true) . ' expected ' . var_export($exp, true) . "\n";
    }
}

$inv = new Invoice(20);
$inv->addLine('Кофе', 3, 15000);
$inv->addLine('Чай', 1, 10000);
$inv->addLine(' Кофе ', 1, 15000);
$inv->applyDiscount(1001);
$t = $inv->totals();
eq(Invoice::formatMoney($t['total']), '689,99', 'example total');
eq($t['lines'][0]['qty'], 4, 'merge qty');
eq($t['lines'][0]['discount'], 858, 'coffee disc');
eq($t['lines'][1]['discount'], 143, 'tea disc');
eq(count($t['lines']), 2, 'lines');
eq($t['vat'], $t['lines'][0]['vat'] + $t['lines'][1]['vat'], 'vat sum');

// README sample line
$i2 = new Invoice();
$i2->addLine('Кофе', 3, 15000);
$i2->applyDiscount(1000);
$t2 = $i2->totals();
eq($t2['lines'][0]['vat'], 7333, 'vat 44000');

// remainder distribution: 3 equal lines, D=100 -> 34,33,33
$i3 = new Invoice(10);
$i3->applyDiscount(60);
$i3->applyDiscount(40);
$i3->addLine('a', 1, 100);
$i3->addLine('b', 1, 100);
$i3->addLine('c', 1, 100);
$t3 = $i3->totals();
eq(array_column($t3['lines'], 'discount'), [34, 33, 33], 'remainders');

// largest remainder wins
$i4 = new Invoice(0);
$i4->addLine('a', 1, 1);
$i4->addLine('b', 1, 2);
$i4->applyDiscount(2);
eq(array_column($i4->totals()['lines'], 'discount'), [1, 1], 'largest rem');  // a: 2/3=0 r2, b: 4/3=1 r1 -> a gets +1
// discount capped
$i5 = new Invoice(20);
$i5->addLine('x', 1, 500);
$i5->applyDiscount(10000);
$t5 = $i5->totals();
eq([$t5['discount'], $t5['total'], $t5['vat']], [500, 0, 0], 'cap');
$i6 = new Invoice(20);
$i6->applyDiscount(5);
eq($i6->totals(), ['lines' => [], 'subtotal' => 0, 'discount' => 0, 'total' => 0, 'vat' => 0], 'empty');

// same name different price
$i7 = new Invoice();
$i7->addLine('A', 1, 1);
$i7->addLine('A', 1, 2);
$i7->addLine('a', 1, 1);
eq(count($i7->totals()['lines']), 3, 'separate');

eq(Invoice::formatMoney(0), '0,00', 'fmt0');
eq(Invoice::formatMoney(123456705), '1 234 567,05', 'fmt big');
eq(Invoice::formatMoney(-100000), '-1 000,00', 'fmt neg');
eq(Invoice::formatMoney(-5), '-0,05', 'fmt neg small');
eq(Invoice::formatMoney(99999), '999,99', 'fmt 999');
eq(Invoice::formatMoney(100000), '1 000,00', 'fmt 1000');

foreach (
    [
        fn() => new Invoice(18),
        fn() => (new Invoice())->addLine('  ', 1, 1),
        fn() => (new Invoice())->addLine('a', 0, 1),
        fn() => (new Invoice())->addLine('a', 1, -1),
        fn() => (new Invoice())->applyDiscount(-1)
    ] as $k => $f
) {
    try {
        $f();
        $fail++;
        echo "NO EXC {$k}\n";
    } catch (InvalidArgumentException) {
    }
}

echo $fail === 0 ? "ok\n" : "{$fail} failed\n";