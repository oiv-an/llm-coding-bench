import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

MSK = timezone(timedelta(hours=3))
CENT = Decimal("0.01")


def D(x):
    if isinstance(x, Decimal):
        return x
    if isinstance(x, float):
        return Decimal(repr(x))
    return Decimal(str(x))


def fmt(d):
    return str(d.quantize(CENT, rounding=ROUND_HALF_UP))


def parse_dt(s):
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def build_report(orders, rates):
    rates = {k: D(v) for k, v in rates.items()}
    days = {}
    cust = {}
    skipped = []
    for o in orders:
        st = o.get("status")
        if st not in ("paid", "refunded"):
            continue
        cur = o.get("currency")
        if cur not in rates:
            skipped.append(o.get("id"))
            continue
        subtotal = sum((D(i["qty"]) * D(i["price"]) for i in o.get("items") or []), Decimal(0))
        disc = Decimal(0)
        dd = o.get("discount")
        if dd:
            v = D(dd.get("value", 0))
            if dd.get("type") == "percent":
                disc = subtotal * v / Decimal(100)
            elif dd.get("type") == "fixed":
                disc = v
        disc = max(Decimal(0), min(disc, subtotal))
        total = ((subtotal - disc) * rates[cur]).quantize(CENT, rounding=ROUND_HALF_UP)
        day = parse_dt(o["created_at"]).astimezone(MSK).date().isoformat()
        rec = days.setdefault(day, {"orders": 0, "revenue": Decimal(0), "refunds": Decimal(0)})
        c = (o.get("customer") or "").strip().lower()
        if st == "paid":
            rec["orders"] += 1
            rec["revenue"] += total
            cust[c] = cust.get(c, Decimal(0)) + total
        else:
            rec["refunds"] += total
            cust[c] = cust.get(c, Decimal(0)) - total
    tr = sum((r["revenue"] for r in days.values()), Decimal(0))
    tf = sum((r["refunds"] for r in days.values()), Decimal(0))
    top = sorted(((k, v) for k, v in cust.items() if v > 0), key=lambda kv: (-kv[1], kv[0]))[:3]
    return {
        "days": [
            {"date": d, "orders": r["orders"], "revenue": fmt(r["revenue"]), "refunds": fmt(r["refunds"])}
            for d, r in sorted(days.items())
        ],
        "total_revenue": fmt(tr),
        "total_refunds": fmt(tf),
        "net": fmt(tr - tf),
        "top_customers": [{"customer": k, "net": fmt(v)} for k, v in top],
        "skipped": skipped,
    }


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        orders = json.load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        rates = json.load(f)
    print(json.dumps(build_report(orders, rates), ensure_ascii=False, indent=2))
