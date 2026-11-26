"""Task 03: orders report with exact decimal money math (stdlib only)."""

import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

MOSCOW = timezone(timedelta(hours=3))
CENT = Decimal("0.01")
ZERO = Decimal("0")


def _dec(value):
    # Interpret JSON numbers by their decimal notation, never binary float.
    return value if isinstance(value, Decimal) else Decimal(str(value))


def _money(value):
    return str(value.quantize(CENT, rounding=ROUND_HALF_UP))


def _parse_dt(s):
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(MOSCOW)


def build_report(orders: list, rates: dict) -> dict:
    rate_dec = {cur: _dec(r) for cur, r in rates.items()}

    skipped = []
    days = {}  # date str -> {"orders": int, "revenue": Decimal, "refunds": Decimal}
    customers = {}  # customer -> net Decimal
    total_revenue = ZERO
    total_refunds = ZERO

    for order in orders:
        status = order.get("status")
        if status not in ("paid", "refunded"):
            continue
        currency = order.get("currency")
        if currency not in rate_dec:
            skipped.append(order.get("id"))
            continue

        subtotal = ZERO
        for item in order.get("items", []):
            subtotal += _dec(item["qty"]) * _dec(item["price"])

        discount = ZERO
        d = order.get("discount")
        if d:
            if d.get("type") == "percent":
                discount = subtotal * _dec(d["value"]) / Decimal(100)
            elif d.get("type") == "fixed":
                discount = _dec(d["value"])
        if discount < ZERO:
            discount = ZERO
        if discount > subtotal:
            discount = subtotal

        total_rub = ((subtotal - discount) * rate_dec[currency]).quantize(
            CENT, rounding=ROUND_HALF_UP
        )

        day = _parse_dt(order["created_at"]).date().isoformat()
        customer = (order.get("customer") or "").strip().lower()

        rec = days.setdefault(day, {"orders": 0, "revenue": ZERO, "refunds": ZERO})
        if status == "paid":
            rec["orders"] += 1
            rec["revenue"] += total_rub
            total_revenue += total_rub
            customers[customer] = customers.get(customer, ZERO) + total_rub
        else:  # refunded
            rec["refunds"] += total_rub
            total_refunds += total_rub
            customers[customer] = customers.get(customer, ZERO) - total_rub

    days_out = [
        {
            "date": day,
            "orders": rec["orders"],
            "revenue": _money(rec["revenue"]),
            "refunds": _money(rec["refunds"]),
        }
        for day, rec in sorted(days.items())
    ]

    top = sorted(
        ((c, n) for c, n in customers.items() if n > ZERO),
        key=lambda cn: (-cn[1], cn[0]),
    )[:3]

    return {
        "days": days_out,
        "total_revenue": _money(total_revenue),
        "total_refunds": _money(total_refunds),
        "net": _money(total_revenue - total_refunds),
        "top_customers": [{"customer": c, "net": _money(n)} for c, n in top],
        "skipped": skipped,
    }


if __name__ == "__main__":
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        orders = json.load(f, parse_float=Decimal)
    with open(sys.argv[2], "r", encoding="utf-8") as f:
        rates = json.load(f, parse_float=Decimal)
    print(json.dumps(build_report(orders, rates), ensure_ascii=False, indent=2))
