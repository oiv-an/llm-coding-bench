#!/usr/bin/env python3
import json
import sys
from datetime import datetime, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP


def _parse_dt(s):
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _to_decimal(v):
    if isinstance(v, (int, float)):
        return Decimal(str(v))
    return Decimal(v)


def _fmt(d):
    return f"{d:.2f}"


def build_report(orders, rates):
    rate_map = {k: _to_decimal(v) for k, v in rates.items()}
    days = {}
    customers = {}
    skipped = []

    msk = timezone(timedelta(hours=3))

    for order in orders:
        status = order.get("status")
        if status not in ("paid", "refunded"):
            continue
        cur = order.get("currency")
        if cur not in rate_map:
            skipped.append(order.get("id"))
            continue

        subtotal = Decimal("0")
        for item in order.get("items", []):
            subtotal += Decimal(str(item.get("qty", 0))) * _to_decimal(item.get("price", "0"))

        disc = Decimal("0")
        discount = order.get("discount")
        if discount and isinstance(discount, dict):
            dtype = discount.get("type")
            dval = _to_decimal(discount.get("value", "0"))
            if dtype == "percent":
                disc = subtotal * dval / Decimal("100")
            elif dtype == "fixed":
                disc = dval
            if disc > subtotal:
                disc = subtotal
            if disc < 0:
                disc = Decimal("0")

        total = (subtotal - disc) * rate_map[cur]
        total = total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        dt = _parse_dt(order.get("created_at"))
        day = dt.astimezone(msk).strftime("%Y-%m-%d")

        day_rec = days.setdefault(day, {"date": day, "orders": 0, "revenue": Decimal("0"), "refunds": Decimal("0")})
        if status == "paid":
            day_rec["orders"] += 1
            day_rec["revenue"] += total
        else:
            day_rec["refunds"] += total

        cust = (order.get("customer") or "").strip().lower()
        if cust:
            c = customers.setdefault(cust, Decimal("0"))
            if status == "paid":
                customers[cust] = c + total
            else:
                customers[cust] = c - total

    day_list = []
    total_rev = Decimal("0")
    total_ref = Decimal("0")
    for d in sorted(days):
        rec = days[d]
        rev = rec["revenue"]
        ref = rec["refunds"]
        total_rev += rev
        total_ref += ref
        day_list.append({
            "date": d,
            "orders": rec["orders"],
            "revenue": _fmt(rev),
            "refunds": _fmt(ref),
        })

    net = total_rev - total_ref

    top = []
    for name, val in customers.items():
        if val > 0:
            top.append((name, val))
    top.sort(key=lambda t: (-t[1], t[0]))
    top = top[:3]

    return {
        "days": day_list,
        "total_revenue": _fmt(total_rev),
        "total_refunds": _fmt(total_ref),
        "net": _fmt(net),
        "top_customers": [{"customer": n, "net": _fmt(v)} for n, v in top],
        "skipped": skipped,
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python3 report.py orders.json rates.json")
    with open(sys.argv[1], encoding="utf-8") as f:
        orders = json.load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        rates = json.load(f)
    result = build_report(orders, rates)
    print(json.dumps(result, ensure_ascii=False, indent=2))
