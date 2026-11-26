import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone, timedelta


def _to_decimal(value):
    if value is None:
        return Decimal('0')
    return Decimal(str(value))


def _fmt(d):
    return str(d.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def _parse_dt(s):
    s = s.strip()
    if s.endswith('Z'):
        s = s[:-1] + '+00:00'
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def build_report(orders, rates):
    msk = timezone(timedelta(hours=3))
    days = {}
    customer_net = {}
    skipped = []
    total_revenue = Decimal('0')
    total_refunds = Decimal('0')

    for order in orders:
        status = order.get('status')
        if status not in ('paid', 'refunded'):
            continue
        currency = order.get('currency')
        if currency not in rates:
            skipped.append(order.get('id'))
            continue

        rate = _to_decimal(rates[currency])
        subtotal = Decimal('0')
        for item in order.get('items', []):
            subtotal += _to_decimal(item.get('qty')) * _to_decimal(item.get('price'))

        discount = Decimal('0')
        disc = order.get('discount')
        if disc:
            dtype = disc.get('type')
            val = _to_decimal(disc.get('value'))
            if dtype == 'percent':
                discount = subtotal * val / Decimal('100')
            elif dtype == 'fixed':
                discount = val
        if discount > subtotal:
            discount = subtotal
        if discount < 0:
            discount = Decimal('0')

        total_rub = ((subtotal - discount) * rate).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

        dt = _parse_dt(order.get('created_at', ''))
        msk_dt = dt.astimezone(msk)
        date_str = msk_dt.strftime('%Y-%m-%d')

        customer = (order.get('customer') or '').strip().lower()

        if date_str not in days:
            days[date_str] = {'date': date_str, 'orders': 0, 'revenue': Decimal('0'), 'refunds': Decimal('0')}

        if status == 'paid':
            days[date_str]['orders'] += 1
            days[date_str]['revenue'] += total_rub
            total_revenue += total_rub
            customer_net[customer] = customer_net.get(customer, Decimal('0')) + total_rub
        else:
            days[date_str]['refunds'] += total_rub
            total_refunds += total_rub
            customer_net[customer] = customer_net.get(customer, Decimal('0')) - total_rub

    days_list = sorted(days.values(), key=lambda d: d['date'])
    for d in days_list:
        d['revenue'] = _fmt(d['revenue'])
        d['refunds'] = _fmt(d['refunds'])

    top = sorted(
        [{'customer': c, 'net': _fmt(n)} for c, n in customer_net.items() if n > 0],
        key=lambda x: (-Decimal(x['net']), x['customer'])
    )[:3]

    net = total_revenue - total_refunds

    return {
        'days': days_list,
        'total_revenue': _fmt(total_revenue),
        'total_refunds': _fmt(total_refunds),
        'net': _fmt(net),
        'top_customers': top,
        'skipped': skipped,
    }


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print('Usage: python3 report.py orders.json rates.json', file=sys.stderr)
        sys.exit(1)
    with open(sys.argv[1], 'r', encoding='utf-8') as f:
        orders = json.load(f)
    with open(sys.argv[2], 'r', encoding='utf-8') as f:
        rates = json.load(f)
    result = build_report(orders, rates)
    print(json.dumps(result, ensure_ascii=False, indent=2))
