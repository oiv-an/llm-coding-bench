"""Task 03: order report with currencies, discounts, timezones, rounding.

build_report(orders, rates) -> dict
CLI: python3 report.py data/orders.json data/rates.json
"""

import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

MSK = timezone(timedelta(hours=3))


def _to_decimal(v):
    if isinstance(v, Decimal):
        return v
    return Decimal(str(v))


def build_report(orders, rates):
    rates = {k: _to_decimal(v) for k, v in rates.items()}
    days = {}
    total_revenue = Decimal("0")
    total_refunds = Decimal("0")
    customer_net = {}
    skipped = []

    for order in orders:
        status = order.get("status")
        if status not in ("paid", "refunded"):
            continue
        cur = order.get("currency")
        if cur not in rates:
            skipped.append(order.get("id"))
            continue

        # subtotal in order currency
        subtotal = Decimal("0")
        for item in order.get("items", []):
            qty = item.get("qty", 0)
            price = _to_decimal(item.get("price", 0))
            subtotal += qty * price

        discount = Decimal("0")
        d = order.get("discount")
        if d:
            if d.get("type") == "percent":
                discount = subtotal * _to_decimal(d.get("value", 0)) / Decimal(100)
            elif d.get("type") == "fixed":
                discount = _to_decimal(d.get("value", 0))
        if discount < 0:
            discount = Decimal("0")
        if discount > subtotal:
            discount = subtotal

        total_rub = (subtotal - discount) * rates[cur]
        total_rub = total_rub.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # Moscow day
        created = order.get("created_at")
        dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        msk = dt.astimezone(MSK)
        day = msk.strftime("%Y-%m-%d")

        customer = (order.get("customer") or "").strip().lower()

        day_entry = days.setdefault(
            day, {"date": day, "orders": 0, "revenue": Decimal("0"), "refunds": Decimal("0")}
        )
        if status == "paid":
            day_entry["orders"] += 1
            day_entry["revenue"] += total_rub
            total_revenue += total_rub
            customer_net[customer] = customer_net.get(customer, Decimal("0")) + total_rub
        else:  # refunded
            day_entry["refunds"] += total_rub
            total_refunds += total_rub
            customer_net[customer] = customer_net.get(customer, Decimal("0")) - total_rub

    net = total_revenue - total_refunds

    day_rows = []
    for d in sorted(days):
        e = days[d]
        day_rows.append(
            {
                "date": e["date"],
                "orders": e["orders"],
                "revenue": f"{e['revenue']:.2f}",
                "refunds": f"{e['refunds']:.2f}",
            }
        )

    top = [(c, v) for c, v in customer_net.items() if v > 0]
    top.sort(key=lambda x: (-x[1], x[0]))
    top_customers = [{"customer": c, "net": f"{v:.2f}"} for c, v in top[:3]]

    return {
        "days": day_rows,
        "total_revenue": f"{total_revenue:.2f}",
        "total_refunds": f"{total_refunds:.2f}",
        "net": f"{net:.2f}",
        "top_customers": top_customers,
        "skipped": skipped,
    }


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        orders_data = json.load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        rates_data = json.load(f)
    result = build_report(orders_data, rates_data)
    print(json.dumps(result, ensure_ascii=False, indent=2))
