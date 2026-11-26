import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timedelta, timezone

MOSCOW = timezone(timedelta(hours=3))


def _dec(v):
    if v is None:
        return Decimal("0")
    if isinstance(v, bool):
        return Decimal(int(v))
    if isinstance(v, (int, float)):
        # JSON number: treat by decimal string representation? Use str to preserve decimal
        return Decimal(str(v))
    return Decimal(str(v).strip())


def _parse_dt(s):
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def build_report(orders, rates):
    rates_d = {k: _dec(v) for k, v in (rates or {}).items()}
    days_map = {}  # date -> {orders, revenue, refunds}
    skipped = []
    customer_net = {}
    total_revenue = Decimal("0")
    total_refunds = Decimal("0")

    for o in orders:
        status = o.get("status")
        if status not in ("paid", "refunded"):
            continue
        cur = o.get("currency")
        if cur not in rates_d:
            skipped.append(o.get("id"))
            continue
        rate = rates_d[cur]
        # subtotal
        subtotal = Decimal("0")
        for it in o.get("items", []):
            qty = int(it["qty"])
            price = _dec(it["price"])
            subtotal += Decimal(qty) * price
        # discount
        disc = o.get("discount")
        discount = Decimal("0")
        if disc:
            dtype = disc.get("type")
            val = _dec(disc.get("value"))
            if dtype == "percent":
                discount = subtotal * val / Decimal(100)
            elif dtype == "fixed":
                discount = val
        if discount < 0:
            discount = Decimal("0")
        if discount > subtotal:
            discount = subtotal
        total_in_cur = subtotal - discount
        total_rub = (total_in_cur * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        dt = _parse_dt(o["created_at"]).astimezone(MOSCOW)
        date = dt.date().isoformat()
        cust = str(o.get("customer", "")).strip().lower()

        days_map.setdefault(date, {"orders": 0, "revenue": Decimal("0"), "refunds": Decimal("0")})
        if status == "paid":
            days_map[date]["orders"] += 1
            days_map[date]["revenue"] += total_rub
            total_revenue += total_rub
            customer_net[cust] = customer_net.get(cust, Decimal("0")) + total_rub
        else:  # refunded
            days_map[date]["refunds"] += total_rub
            total_refunds += total_rub
            customer_net[cust] = customer_net.get(cust, Decimal("0")) - total_rub

    days = []
    for date in sorted(days_map):
        d = days_map[date]
        days.append({
            "date": date,
            "orders": d["orders"],
            "revenue": f"{d['revenue']:.2f}",
            "refunds": f"{d['refunds']:.2f}",
        })

    # top customers
    cand = [(cust, net) for cust, net in customer_net.items() if net > 0]
    cand.sort(key=lambda x: (-x[1], x[0]))
    top = []
    for cust, net in cand[:3]:
        top.append({"customer": cust, "net": f"{net:.2f}"})

    result = {
        "days": days,
        "total_revenue": f"{total_revenue:.2f}",
        "total_refunds": f"{total_refunds:.2f}",
        "net": f"{(total_revenue - total_refunds):.2f}",
        "top_customers": top,
        "skipped": skipped,
    }
    return result


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        with open(sys.argv[1], encoding="utf-8") as f:
            orders = json.load(f)
        with open(sys.argv[2], encoding="utf-8") as f:
            rates = json.load(f)
        print(json.dumps(build_report(orders, rates), ensure_ascii=False, indent=2))