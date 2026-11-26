import json
import sys
from collections import OrderedDict, defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP


def _dec(v):
    if isinstance(v, Decimal):
        return v
    return Decimal(str(v))


def _day(o):
    s = o["created_at"]
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return (dt.astimezone(timezone(timedelta(hours=3)))).date().isoformat()


def build_report(orders, rates):
    rates_d = {k: _dec(v) for k, v in (rates or {}).items()}
    days = OrderedDict()
    skipped = []
    total_revenue = Decimal("0")
    total_refunds = Decimal("0")
    customer_net = defaultdict(Decimal)

    for o in orders:
        status = o.get("status")
        if status not in ("paid", "refunded"):
            continue
        cur = o.get("currency")
        if cur not in rates_d:
            skipped.append(o.get("id"))
            continue
        rate = rates_d[cur]
        subtotal = Decimal("0")
        for it in o.get("items", []):
            subtotal += _dec(it["price"]) * int(it["qty"])
        discount = o.get("discount")
        disc = Decimal("0")
        if discount:
            dtype = discount.get("type")
            val = _dec(discount.get("value", 0))
            if dtype == "percent":
                disc = subtotal * val / Decimal(100)
            elif dtype == "fixed":
                disc = val
        if disc < 0:
            disc = Decimal("0")
        if disc > subtotal:
            disc = subtotal
        total = (subtotal - disc) * rate
        total_q = total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        date = _day(o)
        if date not in days:
            days[date] = {"orders": 0, "revenue": Decimal("0"), "refunds": Decimal("0")}
        d = days[date]
        cust = str(o.get("customer", "")).strip().lower()
        if status == "paid":
            d["orders"] += 1
            d["revenue"] += total_q
            total_revenue += total_q
            customer_net[cust] += total_q
        else:
            d["refunds"] += total_q
            total_refunds += total_q
            customer_net[cust] -= total_q

    days_out = []
    for date in sorted(days):
        d = days[date]
        days_out.append({
            "date": date,
            "orders": d["orders"],
            "revenue": str(d["revenue"].quantize(Decimal("0.01"))),
            "refunds": str(d["refunds"].quantize(Decimal("0.01"))),
        })

    items = [(c, n) for c, n in customer_net.items() if n > 0]
    items.sort(key=lambda x: x[0])
    items.sort(key=lambda x: x[1], reverse=True)
    top = []
    for cust, netv in items[:3]:
        top.append({"customer": cust, "net": str(netv.quantize(Decimal("0.01")))})

    result = {
        "days": days_out,
        "total_revenue": str(total_revenue.quantize(Decimal("0.01"))),
        "total_refunds": str(total_refunds.quantize(Decimal("0.01"))),
        "net": str((total_revenue - total_refunds).quantize(Decimal("0.01"))),
        "top_customers": top,
        "skipped": skipped,
    }
    return result


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        orders = json.load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        rates = json.load(f)
    res = build_report(orders, rates)
    print(json.dumps(res, ensure_ascii=False, indent=2))