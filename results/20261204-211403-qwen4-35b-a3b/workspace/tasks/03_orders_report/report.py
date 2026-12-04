#!/usr/bin/env python3
"""Task 03 — Order report: currencies, discounts, time zones, rounding.

Usage: python3 report.py data/orders.json data/rates.json
Prints build_report(...) result as JSON (ensure_ascii=False, indent=2).
"""

import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

MOSCOW_OFFSET = timedelta(hours=3)  # fixed UTC+3, no DST per spec


def to_decimal(value):
    """Parse a JSON number/string into an exact Decimal via its decimal text."""
    if isinstance(value, bool):
        raise TypeError("bool is not a valid numeric value")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        # Treat by its decimal representation (spec: JSON number as written).
        return Decimal(str(value))
    if isinstance(value, str):
        s = value.strip().replace(",", ".")
        return Decimal(s)
    raise TypeError(f"Unsupported numeric type: {type(value)!r}")


def money_str(dec):
    """Format a Decimal with exactly two decimals."""
    return str(dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def build_report(orders: list, rates: dict) -> dict:
    # Parse exchange rates once (rate to RUB). Missing currency => skipped order.
    rate_map = {}
    for cur, val in rates.items():
        try:
            rate_map[cur] = to_decimal(val)
        except Exception:
            pass  # unusable rate treated as missing

    days = {}              # date -> {"orders": int, "revenue": Decimal, "refunds": Decimal}
    customers = {}         # normalized name -> net Decimal (revenue - refunds)
    skipped = []           # order ids whose currency has no rate

    for order in orders:
        if order.get("status") not in ("paid", "refunded"):
            continue  # silently ignore other statuses

        cur = order.get("currency")
        if cur is None or cur == "":
            # No currency given — treat like unknown currency (goes to skipped).
            skipped.append(order["id"])
            continue
        if cur not in rate_map:
            skipped.append(order["id"])
            continue
        # Subtotal in the order currency.
        subtotal = Decimal(0)
        for item in order.get("items", []):
            subtotal += to_decimal(item["price"]) * int(item["qty"])

        # Discount, clamped to [0, subtotal].
        disc_raw = order.get("discount")
        if not disc_raw:
            discount = Decimal(0)
        elif disc_raw.get("type") == "percent":
            discount = subtotal * to_decimal(disc_raw["value"]) / Decimal(100)
        else:  # fixed (and any unknown type treated as fixed)
            discount = to_decimal(disc_raw["value"])
        if discount > subtotal:
            discount = subtotal
        if discount < 0:
            discount = Decimal(0)

        # Convert and round once per order, half-up to kopecks.
        total_rub = ((subtotal - discount) * rate_map[cur]).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        # Order day in Moscow time (UTC+3). Naive timestamps are UTC.
        ts = order["created_at"]
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        local_dt = dt.astimezone(timezone(MOSCOW_OFFSET))
        day = local_dt.strftime("%Y-%m-%d")

        customer = order["customer"].strip().lower()

        if order["status"] == "paid":
            d = days.setdefault(day, {"orders": 0, "revenue": Decimal(0), "refunds": Decimal(0)})
            d["orders"] += 1
            d["revenue"] += total_rub
            customers[customer] = customers.get(customer, Decimal(0)) + total_rub
        else:  # refunded — refunds only, no order counter
            days.setdefault(day, {"orders": 0, "revenue": Decimal(0), "refunds": Decimal(0)})
            d = days[day]
            d["refunds"] += total_rub
            customers[customer] = customers.get(customer, Decimal(0)) - total_rub

    day_list = [
        {
            "date": date_str,
            "orders": days[date_str]["orders"],
            "revenue": money_str(days[date_str]["revenue"]),
            "refunds": money_str(days[date_str]["refunds"]),
        }
        for date_str in sorted(days)  # only days with counted orders exist here
    ]

    total_revenue = sum((d["revenue"] for d in days.values()), Decimal(0))
    total_refunds = sum((d["refunds"] for d in days.values()), Decimal(0))

    top_customers = [
        {"customer": name, "net": money_str(net)}
        for name, net in sorted(
            ((name, net) for name, net in customers.items() if net > 0),
            key=lambda item: (-item[1], item[0]),
        )[:3]
    ]

    return {
        "days": day_list,
        "total_revenue": money_str(total_revenue),
        "total_refunds": money_str(total_refunds),
        "net": money_str(total_revenue - total_refunds),
        "top_customers": top_customers,
        "skipped": skipped,
    }


def main(argv):
    if len(argv) < 3:
        print("Usage: python3 report.py data/orders.json data/rates.json", file=sys.stderr)
        return 1
    with open(argv[1], encoding="utf-8") as f:
        orders = json.load(f)
    with open(argv[2], encoding="utf-8") as f:
        rates = json.load(f)
    print(json.dumps(build_report(orders, rates), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
