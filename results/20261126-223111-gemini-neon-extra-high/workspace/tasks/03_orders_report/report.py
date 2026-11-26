from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

MSK = timezone(timedelta(hours=3))
ZERO = Decimal("0.00")
CENT = Decimal("0.01")


def _to_decimal(val: Any) -> Decimal:
    if isinstance(val, Decimal):
        return val
    return Decimal(str(val))


def _fmt_money(amount: Decimal) -> str:
    quantized = amount.quantize(CENT, rounding=ROUND_HALF_UP)
    if quantized == 0:
        quantized = ZERO
    return f"{quantized:.2f}"


def _parse_msk_date(created_at: str) -> str:
    dt = datetime.fromisoformat(created_at)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(MSK).date().isoformat()


def build_report(orders: list, rates: dict) -> dict:
    days_map: dict[str, dict[str, Any]] = {}
    customer_net: dict[str, Decimal] = {}
    skipped: list[str] = []
    total_revenue = ZERO
    total_refunds = ZERO

    for order in orders:
        status = order.get("status")
        if status not in ("paid", "refunded"):
            continue

        currency = order.get("currency")
        if currency not in rates:
            skipped.append(order["id"])
            continue

        subtotal = Decimal("0")
        for item in order.get("items", []):
            qty = Decimal(int(item["qty"]))
            price = _to_decimal(item["price"])
            subtotal += qty * price

        discount_info = order.get("discount")
        discount_amount = Decimal("0")
        if discount_info:
            dtype = discount_info.get("type")
            dval = _to_decimal(discount_info.get("value", 0))
            if dtype == "percent":
                discount_amount = subtotal * dval / Decimal("100")
            elif dtype == "fixed":
                discount_amount = dval

        if discount_amount < 0:
            discount_amount = Decimal("0")
        elif discount_amount > subtotal:
            discount_amount = subtotal

        rate = _to_decimal(rates[currency])
        total_rub = ((subtotal - discount_amount) * rate).quantize(
            CENT, rounding=ROUND_HALF_UP
        )

        day_str = _parse_msk_date(order["created_at"])
        day_entry = days_map.setdefault(
            day_str, {"orders": 0, "revenue": ZERO, "refunds": ZERO}
        )

        customer = (order.get("customer") or "").strip().lower()

        if status == "paid":
            day_entry["orders"] += 1
            day_entry["revenue"] += total_rub
            total_revenue += total_rub
            customer_net[customer] = customer_net.get(customer, ZERO) + total_rub
        else:  # refunded
            day_entry["refunds"] += total_rub
            total_refunds += total_rub
            customer_net[customer] = customer_net.get(customer, ZERO) - total_rub

    days_list = [
        {
            "date": date_str,
            "orders": days_map[date_str]["orders"],
            "revenue": _fmt_money(days_map[date_str]["revenue"]),
            "refunds": _fmt_money(days_map[date_str]["refunds"]),
        }
        for date_str in sorted(days_map.keys())
    ]

    positive_customers = [
        (cust, net_val) for cust, net_val in customer_net.items() if net_val > 0
    ]
    positive_customers.sort(key=lambda pair: (-pair[1], pair[0]))
    top_customers = [
        {"customer": cust, "net": _fmt_money(net_val)}
        for cust, net_val in positive_customers[:3]
    ]

    net_total = total_revenue - total_refunds

    return {
        "days": days_list,
        "total_revenue": _fmt_money(total_revenue),
        "total_refunds": _fmt_money(total_refunds),
        "net": _fmt_money(net_total),
        "top_customers": top_customers,
        "skipped": skipped,
    }


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("Usage: python3 report.py orders.json rates.json", file=sys.stderr)
        return 1
    with open(argv[1], "r", encoding="utf-8") as f:
        orders = json.load(f, parse_float=Decimal)
    with open(argv[2], "r", encoding="utf-8") as f:
        rates = json.load(f, parse_float=Decimal)
    result = build_report(orders, rates)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
