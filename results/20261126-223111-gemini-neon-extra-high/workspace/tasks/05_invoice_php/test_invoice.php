<?php

declare(strict_types=1);

require __DIR__ . '/Invoice.php';

function assertSame(mixed $expected, mixed $actual, string $msg = ''): void
{
    if ($expected !== $actual) {
        throw new RuntimeException(
            ($msg !== '' ? $msg . ': ' : '')
                . 'Expected ' . var_export($expected, true)
                . ', got ' . var_export($actual, true)
        );
    }
}

function assertThrows(string $exceptionClass, callable $fn, string $msg = ''): void
{
    try {
        $fn();
    } catch (Throwable $e) {
        if ($e instanceof $exceptionClass) {
            return;
        }
        throw new RuntimeException("Expected {$exceptionClass}, got " . get_class($e) . " ({$msg})");
    }
    throw new RuntimeException("Expected {$exceptionClass} to be thrown ({$msg})");
}

// 1. README example
$inv = new Invoice(20);
$inv->addLine('Кофе', 3, 15000);
$inv->addLine('Чай', 1, 10000);
$inv->addLine('  Кофе  ', 1, 15000); // merges with first line
$inv->applyDiscount(1001);
$t = $inv->totals();
assertSame(70000, $t['subtotal'], 'subtotal');
assertSame(1001, $t['discount'], 'discount');
assertSame(68999, $t['total'], 'total');
assertSame(2, count($t['lines']), 'line count');
assertSame('Кофе', $t['lines'][0]['name']);
assertSame(4, $t['lines'][0]['qty']);
assertSame(60000, $t['lines'][0]['amount']);
assertSame(858, $t['lines'][0]['discount']);
assertSame(59142, $t['lines'][0]['total']);
assertSame(9857, $t['lines'][0]['vat']); // 59142 * 20 / 120 = 9857.0
assertSame('Чай', $t['lines'][1]['name']);
assertSame(143, $t['lines'][1]['discount']);
assertSame(9857, $t['lines'][1]['total']);
assertSame(1643, $t['lines'][1]['vat']); // 9857 * 20 / 120 = 1642.833... -> 1643
assertSame(9857 + 1643, $t['vat'], 'sum of line vats');
assertSame('689,99', Invoice::formatMoney($t['total']));

// 2. README totals structure example
$inv2 = new Invoice(20);
$inv2->addLine('Кофе', 3, 15000);
$inv2->applyDiscount(1000);
assertSame([
    'lines' => [
        [
            'name' => 'Кофе',
            'qty' => 3,
            'unit_price' => 15000,
            'amount' => 45000,
            'discount' => 1000,
            'total' => 44000,
            'vat' => 7333,
        ],
    ],
    'subtotal' => 45000,
    'discount' => 1000,
    'total' => 44000,
    'vat' => 7333,
], $inv2->totals());

// 3. Proportional remainder tie-breaking (earlier line gets extra kopeck)
$inv3 = new Invoice(0);
$inv3->addLine('A', 1, 100);
$inv3->addLine('B', 1, 100);
$inv3->addLine('C', 1, 100);
$inv3->applyDiscount(5);
// 5 * 100 / 300 = 1 rem 200 for each; leftover = 2 -> A and B get +1
$t3 = $inv3->totals();
assertSame([2, 2, 1], array_column($t3['lines'], 'discount'));
assertSame(0, $t3['vat']);

// 4. Higher remainder beats earlier line
$inv4 = new Invoice(10);
$inv4->addLine('Small', 1, 10);
$inv4->addLine('Big', 1, 20);
$inv4->applyDiscount(1);
// Small: 1*10/30 = 0 rem 10; Big: 1*20/30 = 0 rem 20 -> Big gets 1
$t4 = $inv4->totals();
assertSame([0, 1], array_column($t4['lines'], 'discount'));

// 5. Case sensitivity & same name different price & discount before/after lines & capping
$inv5 = new Invoice(20);
$inv5->applyDiscount(50);
$inv5->addLine('кофе', 1, 100);
$inv5->addLine('Кофе', 1, 100);
$inv5->addLine('кофе', 1, 200);
$inv5->applyDiscount(5000); // exceeds subtotal 400
$t5 = $inv5->totals();
assertSame(3, count($t5['lines']));
assertSame(400, $t5['subtotal']);
assertSame(400, $t5['discount']);
assertSame(0, $t5['total']);
assertSame(0, $t5['vat']);

// 6. VAT half-up exact .5 boundary (total = 3 with 20% => 3*20/120 = 0.5 => 1)
$inv6 = new Invoice(20);
$inv6->addLine('Item1', 1, 3);
$inv6->addLine('Item2', 1, 3);
$t6 = $inv6->totals();
assertSame(1, $t6['lines'][0]['vat']);
assertSame(1, $t6['lines'][1]['vat']);
assertSame(2, $t6['vat']); // sum of line VATs (1+1=2), NOT vat of total (6*20/120=1)

// 7. Empty invoice and zero-price lines
$inv7 = new Invoice();
$inv7->applyDiscount(100);
assertSame(['lines' => [], 'subtotal' => 0, 'discount' => 0, 'total' => 0, 'vat' => 0], $inv7->totals());
$inv7->addLine('Free', 2, 0);
$t7 = $inv7->totals();
assertSame(0, $t7['subtotal']);
assertSame(0, $t7['discount']);
assertSame(0, $t7['total']);
assertSame(0, $t7['vat']);

// 8. Large numbers (overflow test for mulDivMod)
$inv8 = new Invoice(20);
$inv8->addLine('HugeA', 1, 5_000_000_000);
$inv8->addLine('HugeB', 1, 5_000_000_000);
$inv8->applyDiscount(3_000_000_001);
$t8 = $inv8->totals();
assertSame(10_000_000_000, $t8['subtotal']);
assertSame(3_000_000_001, $t8['discount']);
assertSame(1_500_000_001, $t8['lines'][0]['discount']);
assertSame(1_500_000_000, $t8['lines'][1]['discount']);

// 9. formatMoney
assertSame('0,00', Invoice::formatMoney(0));
assertSame('0,05', Invoice::formatMoney(5));
assertSame('-0,05', Invoice::formatMoney(-5));
assertSame('1 234 567,05', Invoice::formatMoney(123456705));
assertSame('-1 000,00', Invoice::formatMoney(-100000));
assertSame('999,99', Invoice::formatMoney(99999));
assertSame('1 000,00', Invoice::formatMoney(100000));
assertSame('-92 233 720 368 547 758,08', Invoice::formatMoney(PHP_INT_MIN));

// 10. Validation exceptions
assertThrows(InvalidArgumentException::class, fn() => new Invoice(18), 'vat 18');
assertThrows(InvalidArgumentException::class, fn() => new Invoice(-10), 'vat -10');
assertThrows(InvalidArgumentException::class, fn() => (new Invoice())->addLine('   ', 1, 100), 'empty name');
assertThrows(InvalidArgumentException::class, fn() => (new Invoice())->addLine('A', 0, 100), 'qty 0');
assertThrows(InvalidArgumentException::class, fn() => (new Invoice())->addLine('A', -1, 100), 'qty -1');
assertThrows(InvalidArgumentException::class, fn() => (new Invoice())->addLine('A', 1, -1), 'price -1');
assertThrows(InvalidArgumentException::class, fn() => (new Invoice())->applyDiscount(-1), 'discount -1');

echo "Task 05: ALL TESTS PASSED\n";