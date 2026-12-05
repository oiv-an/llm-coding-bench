#!/usr/bin/env python3
"""Task 03: daily orders report with exact decimal math."""
import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

MSK = timezone(timedelta(hours=3))


def _dec(value) -> Decimal:
    # JSON number or string -> Decimal by its literal representation.
    if isinstance(value, str):
        return Decimal(value.strip())
    if isinstance(value, bool):  # safety, shouldn't appear as a price
        raise ValueError("bool is not a number")
    if isinstance(value, int):
        return Decimal(value)
    # float: take its shortest repr so 0.1 -> "0.1", not binary garbage
    return Decimal(repr(float(value)))


def _money(d: Decimal) -> str:
    return str(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _parse_dt(s: str) -> datetime:
    t = s.strip()
    if t.endswith(("Z", "z")):
        t = t[:-1] + "+00:00"
    dt = datetime.fromisoformat(t)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def build_report(orders: list, rates: dict) -> dict:
    rate_map = {k.upper(): _dec(v) for k, v in (rates or {}).items()}

    days = {}          # date_str -> {"revenue": Decimal, "refunds": Decimal}
    customers = {}     # name -> net Decimal
    skipped = []

    for order in orders:
        status = order.get("status")
        if status not in ("paid", "refunded"):
            continue
        currency = str(order.get("currency", "")).upper()
        if currency not in rate_map:
            skipped.append(order.get("id"))
            continue

        subtotal = Decimal(0)
        for item in order.get("items", []):
            subtotal += _dec(item["qty"]) * _dec(item["price"])

        disc_raw = order.get("discount")
        discount = Decimal(0)
        if isinstance(disc_raw, dict) and disc_raw.get("type"):
            value = _dec(disc_raw.get("value", 0))
            if disc_raw["type"] == "percent":
                discount = subtotal * value / Decimal(100)
            elif disc_raw["type"] == "fixed":
                discount = value
        # Clamp discount into [0, subtotal].
        if discount < 0:
            discount = Decimal(0)
        if discount > subtotal:
            discount = subtotal

        total_rub = (_dec(subtotal - discount) * rate_map[currency]).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        day = _parse_dt(order.get("created_at")).astimezone(MSK).date().isoformat()
        bucket = days.setdefault(day, {"revenue": Decimal(0), "refunds": Decimal(0)})
        if status == "paid":
            bucket["revenue"] += total_rub
        else:
            bucket["refunds"] += total_rub

        name = str(order.get("customer", "")).strip().lower()
        cust = customers.setdefault(name, {"revenue": Decimal(0), "refunds": Decimal(0)})
        if status == "paid":
            cust["revenue"] += total_rub
        else:
            cust["refunds"] += total_rub

    days_out = []
    total_revenue = Decimal(0)
    total_refunds = Decimal(0)
    for day in sorted(days):
        b = days[day]
        days_out.append({
            "date": day,
            "orders": None,  # placeholder, set below
            "revenue": _money(b["revenue"]),
            "refunds": _money(b["refunds"]),
        })

    # Recompute per-day order counters (only paid orders count).
    day_orders = {}
    for order in orders:
        if order.get("status") != "paid":
            continue
        currency = str(order.get("currency", "")).upper()
        if currency not in rate_map:
            continue
        day = _parse_dt(order.get("created_at")).astimezone(MSK).date().isoformat()
        day_orders[day] = day_orders.get(day, 0) + 1
    for d in days_out:
        d["orders"] = day_orders.get(d["date"], 0)

    cust_sorted = []
    for name, c in customers.items():
        net = (c["revenue"] - c["refunds"]).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if net > 0:
            cust_sorted.append((name, net))
    # Top-3 by net desc, then name asc on ties.
    cust_sorted.sort(key=lambda x: (-x[1], x[0]))
    top_customers = [
        {"customer": name, "net": _money(net)} for name, net in cust_sorted[:3]
    ]

    total_revenue = sum(
        (Decimal(d["revenue"]) for d in days_out), Decimal(0)
    )
    total_refunds = sum((Decimal(d["refunds"]) for d in days_out), Decimal(0))
    net_total = (total_revenue - total_refunds).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    return {
        "days": days_out,
        "total_revenue": _money(total_revenue),
        "total_refunds": _money(total_refunds),
        "net": str(net_total.quantize(Decimal("0.01"))),
        "top_customers": top_customers,
        "skipped": skipped,
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: python3 report.py orders.json rates.json", file=sys.stderr)
        sys.exit(1)
    with open(sys.argv[1], encoding="utf-8") as f:
        orders = json.load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        rates = json.load(f)
    print(json.dumps(build_report(orders, rates), ensure_ascii=False, indent=2))