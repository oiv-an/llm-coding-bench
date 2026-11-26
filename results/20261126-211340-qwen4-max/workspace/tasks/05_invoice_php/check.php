<?php

declare(strict_types=1);

require __DIR__ . '/Invoice.php';

function ok(bool $cond, string $msg): void
{
    if (!$cond) {
        fwrite(STDERR, "FAIL: $msg\n");
        exit(1);
    }
}

function throws(callable $fn): bool
{
    try {
        $fn();
    } catch (InvalidArgumentException $e) {
        return true;
    }
    return false;
}

// README example
$inv = new Invoice(20);
$inv->addLine('Кофе', 3, 15000);
$inv->addLine('Чай', 1, 10000);
$inv->addLine('Кофе', 1, 15000);
$inv->applyDiscount(1001);
$t = $inv->totals();
ok($t['subtotal'] === 70000, 'subtotal');
ok($t['discount'] === 1001, 'discount');
ok($t['total'] === 68999, 'total');
ok($t['lines'][0]['qty'] === 4 && $t['lines'][0]['discount'] === 858, 'coffee merged');
ok($t['lines'][1]['discount'] === 143, 'tea discount');
ok($t['lines'][0]['vat'] === intdiv(2 * 59142 * 20 + 120, 240), 'coffee vat');
ok(Invoice::formatMoney($t['total']) === '689,99', 'format example');

// single line from spec: vat 44000*20/120 = 7333.33 -> 7333
$inv2 = new Invoice(20);
$inv2->addLine('Кофе', 3, 15000);
$inv2->applyDiscount(1000);
$t2 = $inv2->totals();
ok($t2['lines'][0] === [
    'name' => 'Кофе',
    'qty' => 3,
    'unit_price' => 15000,
    'amount' => 45000,
    'discount' => 1000,
    'total' => 44000,
    'vat' => 7333
], 'spec line');
ok($t2['vat'] === 7333, 'invoice vat = sum of line vats');

// half-up rounding: total=3, vat 20% -> 3*20/120 = 0.5 -> 1
$inv3 = new Invoice(20);
$inv3->addLine('X', 1, 3);
ok($inv3->totals()['lines'][0]['vat'] === 1, 'half-up 0.5 -> 1');
// total=9, vat 10% -> 9*10/110 = 0.818 -> 1
$inv4 = new Invoice(10);
$inv4->addLine('X', 1, 9);
ok($inv4->totals()['lines'][0]['vat'] === 1, 'vat 10%');
// vat 0
$inv0 = new Invoice(0);
$inv0->addLine('X', 2, 101);
ok($inv0->totals()['vat'] === 0, 'vat 0');

// largest remainder: D=1 over 3 equal lines -> first line gets the penny
$inv5 = new Invoice(0);
$inv5->addLine('A', 1, 100);
$inv5->addLine('B', 1, 100);
$inv5->addLine('C', 1, 100);
$inv5->applyDiscount(1);
$t5 = $inv5->totals();
ok($t5['lines'][0]['discount'] === 1 && $t5['lines'][1]['discount'] === 0
    && $t5['lines'][2]['discount'] === 0, 'tie -> earlier line');
// D=2 over 3 equal lines -> first two lines
$inv5->applyDiscount(1);
$t5 = $inv5->totals();
ok(
    $t5['discount'] === 2 && $t5['lines'][0]['discount'] === 1
        && $t5['lines'][1]['discount'] === 1 && $t5['lines'][2]['discount'] === 0,
    'discounts accumulate'
);
// proportional remainder: amounts 100, 200; D=2: floors 0,1; rems 200,100 -> A gets penny
$inv6 = new Invoice(0);
$inv6->addLine('A', 1, 100);
$inv6->addLine('B', 1, 200);
$inv6->applyDiscount(2);
$t6 = $inv6->totals();
ok($t6['lines'][0]['discount'] === 1 && $t6['lines'][1]['discount'] === 1, 'largest remainder');

// discount clamped to subtotal; discount before lines; empty invoice
$inv7 = new Invoice(20);
$inv7->applyDiscount(999999);
$t7 = $inv7->totals();
ok(
    $t7 === ['lines' => [], 'subtotal' => 0, 'discount' => 0, 'total' => 0, 'vat' => 0],
    'empty invoice, discount before lines'
);
$inv7->addLine('Z', 1, 500);
$t7 = $inv7->totals();
ok($t7['discount'] === 500 && $t7['total'] === 0, 'clamp to subtotal');

// same name different price -> separate line; case-sensitive; trim
$inv8 = new Invoice(20);
$inv8->addLine(' Кофе ', 1, 100);
$inv8->addLine('Кофе', 2, 100);
$inv8->addLine('Кофе', 1, 150);
$inv8->addLine('кофе', 1, 100);
$t8 = $inv8->totals();
ok(count($t8['lines']) === 3, 'merge rules');
ok($t8['lines'][0]['name'] === 'Кофе' && $t8['lines'][0]['qty'] === 3, 'trimmed merge');

// validation
ok(throws(fn() => new Invoice(15)), 'bad vat');
ok(throws(fn() => (new Invoice())->addLine('  ', 1, 100)), 'empty name');
ok(throws(fn() => (new Invoice())->addLine('X', 0, 100)), 'qty 0');
ok(throws(fn() => (new Invoice())->addLine('X', 1, -1)), 'negative price');
ok(throws(fn() => (new Invoice())->applyDiscount(-1)), 'negative discount');

// formatMoney
ok(Invoice::formatMoney(0) === '0,00', 'fmt 0');
ok(Invoice::formatMoney(5) === '0,05', 'fmt 5');
ok(Invoice::formatMoney(123456705) === '1 234 567,05', 'fmt big');
ok(Invoice::formatMoney(-100000) === '-1 000,00', 'fmt negative');
ok(Invoice::formatMoney(-5) === '-0,05', 'fmt -5');
ok(Invoice::formatMoney(100) === '1,00', 'fmt 100');
ok(Invoice::formatMoney(100000) === '1 000,00', 'fmt 1000 rub');
ok(Invoice::formatMoney(PHP_INT_MAX) === '92 233 720 368 547 758,07', 'fmt PHP_INT_MAX');

echo "invoice checks OK\n";