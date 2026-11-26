<?php

declare(strict_types=1);

$R = ['passed' => 0, 'total' => 0, 'fails' => []];

function finish(): void
{
    global $R;
    echo "\n@@RESULT@@" . json_encode($R, JSON_UNESCAPED_UNICODE) . "\n";
    exit(0);
}

function check(string $name, callable $fn): void
{
    global $R;
    $R['total']++;
    try {
        $r = $fn();
        if ($r === true || $r === null) {
            $R['passed']++;
            return;
        }
        $R['fails'][] = $name . ': ' . mb_substr((string)$r, 0, 300);
    } catch (Throwable $e) {
        $R['fails'][] = $name . ': ' . get_class($e) . ' ' . mb_substr($e->getMessage(), 0, 200);
    }
}

function eq($got, $exp)
{
    if ($got === $exp) {
        return true;
    }
    return 'got ' . json_encode($got, JSON_UNESCAPED_UNICODE) . ', expected ' . json_encode($exp, JSON_UNESCAPED_UNICODE);
}

function throwsIAE(callable $fn)
{
    try {
        $fn();
    } catch (InvalidArgumentException $e) {
        return true;
    } catch (Throwable $e) {
        return 'threw ' . get_class($e);
    }
    return 'no exception';
}

$dir = $argv[1];
$file = $dir . '/Invoice.php';
if (!is_file($file)) {
    $R['total'] = 1;
    $R['fails'][] = 'Invoice.php not found';
    finish();
}
$src = file_get_contents($file);
try {
    require $file;
} catch (Throwable $e) {
    $R['total'] = 1;
    $R['fails'][] = 'require failed: ' . $e->getMessage();
    finish();
}
if (!class_exists('Invoice')) {
    $R['total'] = 1;
    $R['fails'][] = 'class Invoice not found';
    finish();
}

check('strict_types declared', fn() => preg_match('/declare\s*\(\s*strict_types\s*=\s*1\s*\)/', $src) ? true : 'missing');
check('class is final', fn() => (new ReflectionClass('Invoice'))->isFinal() ? true : 'not final');

function line(string $n, int $q, int $p, int $a, int $d, int $t, int $v): array
{
    return ['name' => $n, 'qty' => $q, 'unit_price' => $p, 'amount' => $a, 'discount' => $d, 'total' => $t, 'vat' => $v];
}

check('readme example', function () {
    $i = new Invoice(20);
    $i->addLine('Кофе', 3, 15000);
    $i->addLine('Чай', 1, 10000);
    $i->addLine('Кофе', 1, 15000);
    $i->applyDiscount(1001);
    return eq($i->totals(), [
        'lines' => [line('Кофе', 4, 15000, 60000, 858, 59142, 9857), line('Чай', 1, 10000, 10000, 143, 9857, 1643)],
        'subtotal' => 70000,
        'discount' => 1001,
        'total' => 68999,
        'vat' => 11500,
    ]);
});

check('largest remainder + tie by order', function () {
    $i = new Invoice(0);
    $i->addLine('A', 1, 100);
    $i->addLine('B', 1, 100);
    $i->addLine('C', 1, 100);
    $i->applyDiscount(2);
    $t = $i->totals();
    return eq(array_column($t['lines'], 'discount'), [1, 1, 0]);
});

check('largest remainder by size', function () {
    $i = new Invoice(10);
    $i->addLine('A', 1, 100);
    $i->addLine('B', 1, 200);
    $i->addLine('C', 1, 300);
    $i->applyDiscount(5);
    // 5*100/600=0.833 -> 0 r500; 5*200/600=1.666 -> 1 r400; 5*300/600=2.5 -> 2 r300
    $t = $i->totals();
    return eq([array_column($t['lines'], 'discount'), $t['discount'], $t['total']], [[1, 2, 2], 5, 595]);
});

check('vat per line half up', function () {
    $i = new Invoice(20);
    $i->addLine('X', 1, 3);   // 3*20/120 = 0.5 -> 1
    $i->addLine('Y', 1, 9);   // 1.5 -> 2
    $i->addLine('Z', 1, 8);   // 1.333 -> 1
    $t = $i->totals();
    return eq([array_column($t['lines'], 'vat'), $t['vat']], [[1, 2, 1], 4]);
});

check('vat 10', function () {
    $i = new Invoice(10);
    $i->addLine('X', 1, 11055); // 11055*10/110 = 1005.0
    $i->addLine('Y', 1, 11);    // 1.0
    $i->addLine('Z', 1, 165);   // 15.0
    $i->addLine('W', 1, 16);    // 1.4545 -> 1
    $i->addLine('V', 1, 17);    // 1.5454 -> 2
    return eq(array_column($i->totals()['lines'], 'vat'), [1005, 1, 15, 1, 2]);
});

check('discount capped and cumulative', function () {
    $i = new Invoice(0);
    $i->applyDiscount(300);
    $i->addLine('A', 2, 100);
    $i->applyDiscount(50);
    $t = $i->totals();
    return eq([$t['discount'], $t['total'], $t['lines'][0]['discount']], [200, 0, 200]);
});

check('discount accumulates then line added', function () {
    $i = new Invoice(0);
    $i->addLine('A', 1, 1000);
    $i->applyDiscount(100);
    $i->applyDiscount(100);
    $first = $i->totals()['total'];
    $i->addLine('B', 1, 1000);
    $t = $i->totals();
    return eq([$first, $t['total'], array_column($t['lines'], 'discount')], [800, 1800, [100, 100]]);
});

check('empty invoice', function () {
    $i = new Invoice();
    $i->applyDiscount(500);
    return eq($i->totals(), ['lines' => [], 'subtotal' => 0, 'discount' => 0, 'total' => 0, 'vat' => 0]);
});

check('zero priced lines', function () {
    $i = new Invoice();
    $i->addLine('Free', 2, 0);
    $i->applyDiscount(10);
    $t = $i->totals();
    return eq([$t['discount'], $t['lines'][0]['discount'], $t['total']], [0, 0, 0]);
});

check('merge same name+price, trim, case-sensitive', function () {
    $i = new Invoice();
    $i->addLine(' Кофе ', 1, 100);
    $i->addLine('Кофе', 2, 100);
    $i->addLine('кофе', 1, 100);
    $i->addLine('Кофе', 1, 150);
    $i->addLine('Кофе', 5, 100);
    $t = $i->totals();
    return eq(
        array_map(fn($l) => [$l['name'], $l['qty'], $l['unit_price']], $t['lines']),
        [['Кофе', 8, 100], ['кофе', 1, 100], ['Кофе', 1, 150]]
    );
});

check('int types', function () {
    $i = new Invoice();
    $i->addLine('A', 3, 333);
    $i->applyDiscount(7);
    $t = $i->totals();
    foreach (['subtotal', 'discount', 'total', 'vat'] as $k) {
        if (!is_int($t[$k])) return "$k not int";
    }
    foreach ($t['lines'][0] as $k => $v) {
        if ($k !== 'name' && !is_int($v)) return "line $k not int";
    }
    return true;
});

check('big sum distribution exact', function () {
    $i = new Invoice(20);
    $prices = [9999, 12345, 1, 777, 31415, 27182, 500, 999];
    foreach ($prices as $n => $p) {
        $i->addLine("P$n", $n + 1, $p);
    }
    $i->applyDiscount(12345);
    $t = $i->totals();
    $sumD = array_sum(array_column($t['lines'], 'discount'));
    $sumT = array_sum(array_column($t['lines'], 'total'));
    $sumV = array_sum(array_column($t['lines'], 'vat'));
    return eq([
        $sumD,
        $t['discount'],
        $sumT,
        $t['total'],
        $sumV === $t['vat'],
        array_column($t['lines'], 'discount')
    ], [
        12345,
        12345,
        $t['subtotal'] - 12345,
        $t['subtotal'] - 12345,
        true,
        [334, 825, 0, 104, 5248, 5450, 117, 267]
    ]);
});

check('bad vat', fn() => throwsIAE(fn() => new Invoice(18)));
check('bad qty', fn() => throwsIAE(fn() => (new Invoice())->addLine('A', 0, 1)));
check('bad price', fn() => throwsIAE(fn() => (new Invoice())->addLine('A', 1, -1)));
check('bad name', fn() => throwsIAE(fn() => (new Invoice())->addLine('   ', 1, 1)));
check('bad discount', fn() => throwsIAE(fn() => (new Invoice())->applyDiscount(-1)));
check('vat 0 allowed', fn() => (new Invoice(0)) instanceof Invoice);

$F = [
    [0, '0,00'],
    [5, '0,05'],
    [100, '1,00'],
    [123456705, '1 234 567,05'],
    [-100000, '-1 000,00'],
    [-5, '-0,05'],
    [99999, '999,99'],
    [100000, '1 000,00'],
    [10000000000, '100 000 000,00'],
];
foreach ($F as [$k, $exp]) {
    check("formatMoney $k", fn() => eq(Invoice::formatMoney($k), $exp));
}

finish();
