#!/usr/bin/env python3
"""Build a sales report from orders and currency rates."""

import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

MSK = timezone(timedelta(hours=3))
CENT = Decimal("0.01")


def _dec(value) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        return Decimal(int(value))
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        return Decimal(str(value))
    return Decimal(str(value))


def _money(value: Decimal) -> str:
    return format(value.quantize(CENT, rounding=ROUND_HALF_UP), ".2f")


def _order_day(created_at: str):
    dt = datetime.fromisoformat(created_at)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(MSK).date()


def build_report(orders: list, rates: dict) -> dict:
    rate_map = {code: _dec(rate) for code, rate in rates.items()}
    days = {}
    skipped = []
    customers = {}

    for order in orders:
        status = order.get("status")
        if status not in ("paid", "refunded"):
            continue
        currency = order.get("currency")
        if currency not in rate_map:
            skipped.append(order.get("id"))
            continue

        subtotal = Decimal(0)
        for item in order.get("items", []):
            subtotal += int(item["qty"]) * _dec(item["price"])

        discount = Decimal(0)
        disc = order.get("discount")
        if disc:
            dtype = disc.get("type")
            dvalue = _dec(disc.get("value", 0))
            if dtype == "percent":
                discount = subtotal * dvalue / Decimal(100)
            elif dtype == "fixed":
                discount = dvalue
        if discount < 0:
            discount = Decimal(0)
        if discount > subtotal:
            discount = subtotal

        total = (subtotal - discount) * rate_map[currency]
        total = total.quantize(CENT, rounding=ROUND_HALF_UP)

        day = _order_day(order["created_at"]).isoformat()
        entry = days.setdefault(
            day, {"date": day, "orders": 0, "revenue": Decimal(0), "refunds": Decimal(0)}
        )
        customer = str(order.get("customer", "")).strip().lower()
        cust_net = customers.setdefault(customer, Decimal(0))
        if status == "paid":
            entry["orders"] += 1
            entry["revenue"] += total
            customers[customer] = cust_net + total
        else:
            entry["refunds"] += total
            customers[customer] = cust_net - total

    day_rows = []
    total_revenue = Decimal(0)
    total_refunds = Decimal(0)
    for day in sorted(days):
        entry = days[day]
        total_revenue += entry["revenue"]
        total_refunds += entry["refunds"]
        day_rows.append(
            {
                "date": day,
                "orders": entry["orders"],
                "revenue": _money(entry["revenue"]),
                "refunds": _money(entry["refunds"]),
            }
        )

    net = total_revenue - total_refunds
    positive = [(name, value) for name, value in customers.items() if value > 0]
    positive.sort(key=lambda item: (-item[1], item[0]))
    top_customers = [
        {"customer": name, "net": _money(value)} for name, value in positive[:3]
    ]

    return {
        "days": day_rows,
        "total_revenue": _money(total_revenue),
        "total_refunds": _money(total_refunds),
        "net": _money(net),
        "top_customers": top_customers,
        "skipped": skipped,
    }


def main() -> None:
    with open(sys.argv[1], encoding="utf-8") as f:
        orders = json.load(f, parse_float=Decimal)
    with open(sys.argv[2], encoding="utf-8") as f:
        rates = json.load(f, parse_float=Decimal)
    result = build_report(orders, rates)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()