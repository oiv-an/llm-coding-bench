#!/usr/bin/env python3
"""Build a deterministic order report with exact decimal arithmetic."""

import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
UTC = timezone.utc
MOSCOW = timezone(timedelta(hours=3))


def _decimal(value):
    return Decimal(str(value))


def _money(value):
    return format(value.quantize(CENT, rounding=ROUND_HALF_UP), ".2f")


def _date(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(MOSCOW).date().isoformat()


def build_report(orders: list, rates: dict) -> dict:
    rates_decimal = {currency: _decimal(rate) for currency, rate in rates.items()}
    days = {}
    skipped = []
    customers = defaultdict(lambda: {"revenue": Decimal(0), "refunds": Decimal(0)})
    total_revenue = Decimal(0)
    total_refunds = Decimal(0)

    for order in orders:
        status = order.get("status")
        if status not in ("paid", "refunded"):
            continue
        currency = order.get("currency")
        if currency not in rates_decimal:
            skipped.append(order.get("id"))
            continue

        subtotal = sum((_decimal(item["price"]) * int(item["qty"]) for item in order.get("items", [])), Decimal(0))
        discount = order.get("discount")
        amount_off = Decimal(0)
        if discount:
            value = _decimal(discount.get("value", 0))
            if discount.get("type") == "percent":
                amount_off = subtotal * value / Decimal(100)
            elif discount.get("type") == "fixed":
                amount_off = value
        amount_off = min(subtotal, max(Decimal(0), amount_off))
        total_rub = ((subtotal - amount_off) * rates_decimal[currency]).quantize(CENT, rounding=ROUND_HALF_UP)

        day = _date(order["created_at"])
        bucket = days.setdefault(day, {"orders": 0, "revenue": Decimal(0), "refunds": Decimal(0)})
        customer = (order.get("customer") or "").strip().lower()
        if status == "paid":
            bucket["orders"] += 1
            bucket["revenue"] += total_rub
            total_revenue += total_rub
            customers[customer]["revenue"] += total_rub
        else:
            bucket["refunds"] += total_rub
            total_refunds += total_rub
            customers[customer]["refunds"] += total_rub

    day_rows = [
        {"date": day, "orders": data["orders"], "revenue": _money(data["revenue"]), "refunds": _money(data["refunds"])}
        for day, data in sorted(days.items())
    ]
    top_customers = []
    customer_nets = [(name, data["revenue"] - data["refunds"]) for name, data in customers.items()]
    for name, net in sorted((entry for entry in customer_nets if entry[1] > 0), key=lambda entry: (-entry[1], entry[0]))[:3]:
        top_customers.append({"customer": name, "net": _money(net)})

    return {
        "days": day_rows,
        "total_revenue": _money(total_revenue),
        "total_refunds": _money(total_refunds),
        "net": _money(total_revenue - total_refunds),
        "top_customers": top_customers,
        "skipped": skipped,
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python3 report.py data/orders.json data/rates.json")
    with open(sys.argv[1], encoding="utf-8") as f:
        orders = json.load(f, parse_float=Decimal)
    with open(sys.argv[2], encoding="utf-8") as f:
        rates = json.load(f, parse_float=Decimal)
    print(json.dumps(build_report(orders, rates), ensure_ascii=False, indent=2))
