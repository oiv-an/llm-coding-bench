import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP


CENT = Decimal("0.01")
MSK = timezone(timedelta(hours=3))


def _dec(value) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        return Decimal(int(value))
    return Decimal(str(value))


def _money(value: Decimal) -> str:
    return str(value.quantize(CENT, rounding=ROUND_HALF_UP))


def _parse_dt(value: str) -> datetime:
    s = value.strip()
    if s.endswith("Z") or s.endswith("z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(MSK)


def build_report(orders: list, rates: dict) -> dict:
    rate_map = {str(k): _dec(v) for k, v in rates.items()}

    days = {}
    total_revenue = Decimal("0.00")
    total_refunds = Decimal("0.00")
    customer_net = {}
    skipped = []

    for order in orders:
        status = order.get("status")
        if status not in ("paid", "refunded"):
            continue

        currency = order.get("currency")
        if currency not in rate_map:
            skipped.append(order.get("id"))
            continue

        subtotal = Decimal("0")
        for item in order.get("items") or []:
            qty = int(item.get("qty", 0))
            price = _dec(item.get("price", "0"))
            subtotal += qty * price

        discount = order.get("discount")
        discount_amount = Decimal("0")
        if discount:
            dtype = discount.get("type")
            dvalue = _dec(discount.get("value", "0"))
            if dtype == "percent":
                discount_amount = subtotal * dvalue / Decimal("100")
            elif dtype == "fixed":
                discount_amount = dvalue
            if discount_amount < 0:
                discount_amount = Decimal("0")
            if discount_amount > subtotal:
                discount_amount = subtotal

        total = (subtotal - discount_amount) * rate_map[currency]
        total = total.quantize(CENT, rounding=ROUND_HALF_UP)

        date = _parse_dt(order["created_at"]).strftime("%Y-%m-%d")
        day = days.setdefault(date, {"orders": 0, "revenue": Decimal("0.00"), "refunds": Decimal("0.00")})

        customer = str(order.get("customer") or "").strip().lower()
        if status == "paid":
            day["orders"] += 1
            day["revenue"] += total
            total_revenue += total
            customer_net[customer] = customer_net.get(customer, Decimal("0.00")) + total
        else:
            day["refunds"] += total
            total_refunds += total
            customer_net[customer] = customer_net.get(customer, Decimal("0.00")) - total

    days_out = []
    for date in sorted(days):
        d = days[date]
        days_out.append({
            "date": date,
            "orders": d["orders"],
            "revenue": _money(d["revenue"]),
            "refunds": _money(d["refunds"]),
        })

    top = [
        {"customer": name, "net": _money(net)}
        for name, net in customer_net.items()
        if net > 0
    ]
    top.sort(key=lambda x: (-Decimal(x["net"]), x["customer"]))
    top = top[:3]

    net_total = total_revenue - total_refunds

    return {
        "days": days_out,
        "total_revenue": _money(total_revenue),
        "total_refunds": _money(total_refunds),
        "net": _money(net_total),
        "top_customers": top,
        "skipped": skipped,
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python3 report.py orders.json rates.json", file=sys.stderr)
        sys.exit(1)
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        orders_data = json.load(f, parse_float=Decimal)
    with open(sys.argv[2], "r", encoding="utf-8") as f:
        rates_data = json.load(f, parse_float=Decimal)
    result = build_report(orders_data, rates_data)
    print(json.dumps(result, ensure_ascii=False, indent=2))
