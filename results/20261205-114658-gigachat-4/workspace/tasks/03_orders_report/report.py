#!/usr/bin/env python3
import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone, timedelta


def _dec(x):
    if isinstance(x, Decimal):
        return x
    return Decimal(str(x))


def _parse_dt(s: str) -> datetime:
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _moscow_date(dt: datetime) -> str:
    msk = dt.astimezone(timezone(timedelta(hours=3)))
    return msk.strftime("%Y-%m-%d")


def _fmt(d: Decimal) -> str:
    return f"{d.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}"


def build_report(orders: list, rates: dict) -> dict:
    rates = {k: _dec(v) for k, v in rates.items()}

    day_rev = {}
    day_refunds = {}
    day_orders = {}
    cust_net = {}
    skipped = []

    for o in orders:
        status = o.get("status")
        if status not in ("paid", "refunded"):
            continue
        cur = o.get("currency")
        if cur not in rates:
            skipped.append(o.get("id"))
            continue
        rate = rates[cur]

        subtotal = Decimal("0")
        for it in o.get("items", []):
            qty = int(it["qty"])
            price = _dec(it["price"])
            subtotal += qty * price

        disc = Decimal("0")
        d = o.get("discount")
        if d and d.get("type") in ("percent", "fixed"):
            val = _dec(d.get("value", "0"))
            if d["type"] == "percent":
                disc = subtotal * val / Decimal("100")
            else:
                disc = val
            if disc > subtotal:
                disc = subtotal
            if disc < 0:
                disc = Decimal("0")

        total_rub = (subtotal - disc) * rate
        total_rub = total_rub.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        day = _moscow_date(_parse_dt(o["created_at"]))
        customer = o.get("customer", "").strip().lower()

        if day not in day_rev:
            day_rev[day] = Decimal("0")
            day_refunds[day] = Decimal("0")
            day_orders[day] = 0
        if customer not in cust_net:
            cust_net[customer] = Decimal("0")

        if status == "paid":
            day_rev[day] += total_rub
            day_orders[day] += 1
            cust_net[customer] += total_rub
        else:
            day_refunds[day] += total_rub
            cust_net[customer] -= total_rub

    days = []
    for d in sorted(day_rev.keys()):
        days.append({
            "date": d,
            "orders": day_orders[d],
            "revenue": _fmt(day_rev[d]),
            "refunds": _fmt(day_refunds[d]),
        })

    total_revenue = sum(day_rev.values(), Decimal("0"))
    total_refunds = sum(day_refunds.values(), Decimal("0"))
    net = total_revenue - total_refunds

    top = []
    for name, val in cust_net.items():
        if val > 0:
            top.append((name, val))
    top.sort(key=lambda x: (-x[1], x[0]))
    top = top[:3]
    top_customers = [{"customer": n, "net": _fmt(v)} for n, v in top]

    return {
        "days": days,
        "total_revenue": _fmt(total_revenue),
        "total_refunds": _fmt(total_refunds),
        "net": _fmt(net),
        "top_customers": top_customers,
        "skipped": skipped,
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: python3 report.py data/orders.json data/rates.json", file=sys.stderr)
        sys.exit(1)
    with open(sys.argv[1], encoding="utf-8") as f:
        orders = json.load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        rates = json.load(f)
    result = build_report(orders, rates)
    print(json.dumps(result, ensure_ascii=False, indent=2))
