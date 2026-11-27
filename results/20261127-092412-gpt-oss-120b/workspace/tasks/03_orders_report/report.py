# report.py
# Решение задачи 03: формирование отчёта по заказам.
# Требования реализованы согласно README.md.

import sys
import json
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone, timedelta
from collections import defaultdict

# ----- Вспомогательные функции -----

def _parse_timestamp(ts: str) -> datetime:
    """Парсит ISO‑8601 строку в datetime с учётом зоны.
    Поддерживает суффикс \"Z\" (UTC), смещение ±HH:MM и отсутствие зоны (тогда считается UTC).
    """
    if ts.endswith('Z'):
        ts = ts[:-1] + '+00:00'
    try:
        dt = datetime.fromisoformat(ts)
    except ValueError:
        # fallback: replace space with T
        dt = datetime.fromisoformat(ts.replace(' ', 'T'))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _to_moscow(dt: datetime) -> datetime:
    """Переводит datetime в московское время (UTC+3) без учёта DST."""
    moscow_tz = timezone(timedelta(hours=3))
    return dt.astimezone(moscow_tz)


def _to_decimal(value) -> Decimal:
    """Преобразует значение из JSON (строка или число) в Decimal без потерь точности."""
    # Приводим к строке, чтобы Decimal отработал корректно и не потерял точность у float
    return Decimal(str(value))


def _round_half_up(value: Decimal) -> Decimal:
    """Округление к двум знакам после запятой по правилу «половина вверх»."""
    return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

# ----- Основная логика -----

def build_report(orders: list, rates: dict) -> dict:
    """Строит отчёт согласно спецификации.
    orders – список словарей, rates – словарь валют к рублю (значения могут быть строкой или числом).
    """
    # Приведём курсы к Decimal
    rates_dec = {cur: _to_decimal(rate) for cur, rate in rates.items()}

    days_data = defaultdict(lambda: {'orders': 0, 'revenue': Decimal('0'), 'refunds': Decimal('0')})
    total_revenue = Decimal('0')
    total_refunds = Decimal('0')
    customer_net = defaultdict(Decimal)
    skipped = []

    for order in orders:
        status = order.get('status')
        if status not in ('paid', 'refunded'):
            # остальные статусы игнорируем полностью
            continue
        currency = order.get('currency')
        if currency not in rates_dec:
            # пропускаем, но сохраняем id
            skipped.append(order.get('id'))
            continue
        # ---- субтотал ----
        subtotal = Decimal('0')
        for item in order.get('items', []):
            qty = int(item.get('qty', 0))
            price = _to_decimal(item.get('price'))
            subtotal += price * qty
        # ---- discount ----
        discount_info = order.get('discount')
        discount = Decimal('0')
        if discount_info:
            dtype = discount_info.get('type')
            dvalue = _to_decimal(discount_info.get('value'))
            if dtype == 'percent':
                discount = subtotal * dvalue / Decimal('100')
            elif dtype == 'fixed':
                discount = dvalue
            # Ограничиваем диапазон
            if discount < Decimal('0'):
                discount = Decimal('0')
            if discount > subtotal:
                discount = subtotal
        # ---- total in RUB ----
        total = (subtotal - discount) * rates_dec[currency]
        total_rub = _round_half_up(total)

        # ---- дата в Москве ----
        created_at = order.get('created_at')
        dt = _to_moscow(_parse_timestamp(created_at))
        date_str = dt.date().isoformat()

        # ---- агрегируем ----
        if status == 'paid':
            days_data[date_str]['orders'] += 1
            days_data[date_str]['revenue'] += total_rub
            total_revenue += total_rub
        else:  # refunded
            days_data[date_str]['refunds'] += total_rub
            total_refunds += total_rub

        # ---- клиент ----
        customer_raw = order.get('customer', '')
        customer = customer_raw.strip().lower()
        if status == 'paid':
            customer_net[customer] += total_rub
        else:  # refunded
            customer_net[customer] -= total_rub

    # Формируем список дней, сортировка по дате
    days_list = []
    for date in sorted(days_data.keys()):
        data = days_data[date]
        # Пропускаем дни без заказов (могут быть только refunds?)
        if data['orders'] == 0 and data['revenue'] == 0 and data['refunds'] == 0:
            continue
        days_list.append({
            'date': date,
            'orders': data['orders'],
            'revenue': f"{_round_half_up(data['revenue']):.2f}",
            'refunds': f"{_round_half_up(data['refunds']):.2f}",
        })

    # Итоги
    total_revenue_str = f"{_round_half_up(total_revenue):.2f}"
    total_refunds_str = f"{_round_half_up(total_refunds):.2f}"
    net = total_revenue - total_refunds
    net_str = f"{_round_half_up(net):.2f}"

    # Топ‑клиенты
    filtered_customers = [(cust, val) for cust, val in customer_net.items() if val > 0]
    # Сортировка: net descending, затем имя asc
    filtered_customers.sort(key=lambda x: (-x[1], x[0]))
    top_customers = [
        {'customer': cust, 'net': f"{_round_half_up(val):.2f}"}
        for cust, val in filtered_customers[:3]
    ]

    result = {
        'days': days_list,
        'total_revenue': total_revenue_str,
        'total_refunds': total_refunds_str,
        'net': net_str,
        'top_customers': top_customers,
        'skipped': skipped,
    }
    return result

# ----- CLI -----
if __name__ == '__main__':
    if len(sys.argv) != 3:
        print('Usage: python3 report.py <orders.json> <rates.json>')
        sys.exit(1)
    orders_path = sys.argv[1]
    rates_path = sys.argv[2]
    with open(orders_path, encoding='utf-8') as f:
        orders_data = json.load(f)
    with open(rates_path, encoding='utf-8') as f:
        rates_data = json.load(f)
    report = build_report(orders_data, rates_data)
    print(json.dumps(report, ensure_ascii=False, indent=2))
