#!/usr/bin/env python3
import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any


def parse_decimal(value) -> Decimal:
    """Преобразовать строку или число в Decimal."""
    if isinstance(value, (int, float)):
        # преобразование через строку для точности
        return Decimal(str(value))
    elif isinstance(value, str):
        return Decimal(value)
    else:
        raise ValueError(f"Invalid decimal value: {value}")


def parse_datetime_to_moscow(date_str: str) -> datetime:
    """Преобразовать ISO строку в datetime московского времени (UTC+3)."""
    # парсим с возможным смещением
    dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
    # преобразуем в UTC
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    # переводим в московское время (UTC+3)
    moscow_tz = timezone(timedelta(hours=3))
    return dt.astimezone(moscow_tz)


def day_key(dt: datetime) -> str:
    """Возвращает строку даты YYYY-MM-DD."""
    return dt.strftime('%Y-%m-%d')


def calculate_subtotal(items: List[Dict[str, Any]]) -> Decimal:
    """Сумма позиций в валюте заказа."""
    subtotal = Decimal('0')
    for item in items:
        qty = item['qty']
        price = parse_decimal(item['price'])
        subtotal += Decimal(qty) * price
    return subtotal


def calculate_discount(discount: Any, subtotal: Decimal) -> Decimal:
    """Рассчитать скидку."""
    if discount is None:
        return Decimal('0')
    d_type = discount['type']
    value = parse_decimal(discount['value'])
    if d_type == 'percent':
        discount_amount = subtotal * value / Decimal('100')
    elif d_type == 'fixed':
        discount_amount = value
    else:
        discount_amount = Decimal('0')
    # ограничения
    if discount_amount < Decimal('0'):
        discount_amount = Decimal('0')
    if discount_amount > subtotal:
        discount_amount = subtotal
    return discount_amount


def round_to_kopecks(amount: Decimal) -> Decimal:
    """Округлить до двух знаков (копейки) по ROUND_HALF_UP."""
    return amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def build_report(orders: List[Dict[str, Any]], rates: Dict[str, Any]) -> Dict[str, Any]:
    """Основная функция."""
    # нормализовать курсы в Decimal
    rates_decimal = {k: parse_decimal(v) for k, v in rates.items()}
    
    skipped = []
    days = {}
    customers = {}
    
    for order in orders:
        order_id = order['id']
        status = order['status']
        if status not in ('paid', 'refunded'):
            continue
        
        currency = order['currency']
        if currency not in rates_decimal:
            skipped.append(order_id)
            continue
        
        # нормализация клиента
        customer = order['customer'].strip().lower()
        
        # дата в московском времени
        moscow_dt = parse_datetime_to_moscow(order['created_at'])
        day = day_key(moscow_dt)
        
        # подсчёт
        subtotal = calculate_subtotal(order['items'])
        discount = calculate_discount(order.get('discount'), subtotal)
        total_in_currency = subtotal - discount
        
        # конвертация в рубли
        rate = rates_decimal[currency]
        total_rub = total_in_currency * rate
        total_rub_rounded = round_to_kopecks(total_rub)
        
        # инициализация дня
        if day not in days:
            days[day] = {'date': day, 'orders': 0, 'revenue': Decimal('0'), 'refunds': Decimal('0')}
        
        # обновление дня
        if status == 'paid':
            days[day]['orders'] += 1
            days[day]['revenue'] += total_rub_rounded
        elif status == 'refunded':
            days[day]['refunds'] += total_rub_rounded
        
        # обновление клиента
        if customer not in customers:
            customers[customer] = {'revenue': Decimal('0'), 'refunds': Decimal('0')}
        if status == 'paid':
            customers[customer]['revenue'] += total_rub_rounded
        elif status == 'refunded':
            customers[customer]['refunds'] += total_rub_rounded
    
    # преобразование сумм в строки с двумя знаками
    def format_decimal(d: Decimal) -> str:
        return '{:.2f}'.format(d)
    
    # подготовка дней
    days_list = []
    for day in sorted(days.keys()):
        d = days[day]
        days_list.append({
            'date': d['date'],
            'orders': d['orders'],
            'revenue': format_decimal(d['revenue']),
            'refunds': format_decimal(d['refunds'])
        })
    
    total_revenue = sum(d['revenue'] for d in days.values())
    total_refunds = sum(d['refunds'] for d in days.values())
    net_total = total_revenue - total_refunds
    
    # топ клиентов
    top_customers = []
    for cust, data in customers.items():
        net = data['revenue'] - data['refunds']
        if net > Decimal('0'):
            top_customers.append({'customer': cust, 'net': format_decimal(net)})
    
    # сортировка по net убыванию, затем по имени возрастанию
    top_customers.sort(key=lambda x: (-parse_decimal(x['net']), x['customer']))
    top_customers = top_customers[:3]
    
    total_revenue_str = format_decimal(total_revenue)
    total_refunds_str = format_decimal(total_refunds)
    net_total_str = format_decimal(net_total)
    
    return {
        'days': days_list,
        'total_revenue': total_revenue_str,
        'total_refunds': total_refunds_str,
        'net': net_total_str,
        'top_customers': top_customers,
        'skipped': skipped
    }


def main():
    if len(sys.argv) != 3:
        print('Usage: python3 report.py orders.json rates.json')
        sys.exit(1)
    
    orders_path = sys.argv[1]
    rates_path = sys.argv[2]
    
    with open(orders_path, 'r', encoding='utf-8') as f:
        orders = json.load(f)
    with open(rates_path, 'r', encoding='utf-8') as f:
        rates = json.load(f)
    
    result = build_report(orders, rates)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()