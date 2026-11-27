import json
from report import _parse_timestamp, _to_moscow, _to_decimal, _round_half_up
from decimal import Decimal

orders = json.load(open('tasks/03_orders_report/data/orders.json', encoding='utf-8'))
rates = json.load(open('tasks/03_orders_report/data/rates.json', encoding='utf-8'))

for order in orders:
    status = order.get('status')
    if status not in ('paid', 'refunded'):
        continue
    currency = order.get('currency')
    if currency not in rates:
        continue
    subtotal = Decimal('0')
    for item in order.get('items', []):
        qty = int(item.get('qty', 0))
        price = _to_decimal(item.get('price'))
        subtotal += price * qty
    discount = Decimal('0')
    disc = order.get('discount')
    if disc:
        dtype = disc.get('type')
        dval = _to_decimal(disc.get('value'))
        if dtype == 'percent':
            discount = subtotal * dval / Decimal('100')
        else:
            discount = dval
        if discount < 0:
            discount = Decimal('0')
        if discount > subtotal:
            discount = subtotal
    total = (subtotal - discount) * Decimal(str(rates[currency]))
    total_rub = _round_half_up(total)
    dt = _to_moscow(_parse_timestamp(order.get('created_at')))
    print(order['id'], status, currency, 'date', dt.date(), 'total_rub', total_rub)
