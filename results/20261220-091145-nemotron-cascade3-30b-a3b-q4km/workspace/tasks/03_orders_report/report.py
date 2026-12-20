import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

LOG_RE = __import__("re").compile(r'(\S+) \S+ \S+ \[([^\]]*)\] "([^"]*)" (\d{3}) (-|\d+)')


def dec(v):
    return Decimal(str(v))


def parse_dt(s):
    for fmt in ("%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S"):
        try:
            dt = datetime.strptime(s, fmt)
            break
        except ValueError:
            continue
    else:
        raise ValueError(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def q2(d):
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def money(d):
    return str(q2(d))


def build_report(orders, rates):
    rate_map = {k: dec(v) for k, v in rates.items()}
    days = {}
    total_revenue = Decimal("0")
    total_refunds = Decimal("0")
    customer_net = {}
    skipped = []
    counted = []

    for o in orders:
        if o.get("status") not in ("paid", "refunded"):
            continue
        cur = o.get("currency")
        if cur not in rate_map:
            skipped.append(o["id"])
            continue
        rate = rate_map[cur]
        subtotal = Decimal("0")
        for it in o.get("items", []):
            subtotal += dec(it["qty"]) * dec(it["price"])
        disc = Decimal("0")
        dspec = o.get("discount")
        if dspec:
            v = dec(dspec["value"])
            if dspec["type"] == "percent":
                disc = subtotal * v / Decimal("100")
            else:
                disc = v
        disc = max(Decimal("0"), min(disc, subtotal))
        total_rub = q2((subtotal - disc) * rate)
        dt = parse_dt(o["created_at"])
        day = (dt + timedelta(hours=3)).date().isoformat()
        if o["status"] == "paid":
            total_revenue += total_rub
            counted.append((day, o["id"]))
        else:
            total_refunds += total_rub
        rec = days.setdefault(day, {"orders": 0, "revenue": Decimal("0"), "refunds": Decimal("0")})
        rec["orders"] += 1 if o["status"] == "paid" else 0
        if o["status"] == "paid":
            rec["revenue"] += total_rub
        else:
            rec["refunds"] += total_rub
        c = o["customer"].strip().lower()
        net = customer_net.setdefault(c, {"rev": Decimal("0"), "ref": Decimal("0")})
        if o["status"] == "paid":
            net["rev"] += total_rub
        else:
            net["ref"] += total_rub
        counted.append(("c", c, total_rub))

    day_list = []
    for d in sorted(days):
        r = days[d]
        day_list.append({
            "date": d,
            "orders": r["orders"],
            "revenue": money(r["revenue"]),
            "refunds": money(r["refunds"]),
        })

    top = []
    for c, n in customer_net.items():
        net = n["rev"] - n["ref"]
        if net > 0:
            top.append((net, c))
    top.sort(key=lambda x: (-x[0], x[1]))
    top_customers = [{"customer": c, "net": money(net)} for net, c in top[:3]]

    total_rev_str = money(total_revenue)
    total_ref_str = money(total_refunds)
    net_total = money(total_revenue - total_refunds)
    return {
        "days": day_list,
        "total_revenue": total_rev_str,
        "total_refunds": total_ref_str,
        "net": net_total,
        "top_customers": top_customers,
        "skipped": skipped,
    }


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        orders = json.load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        rates = json.load(f)
    print(json.dumps(build_report(orders, rates), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
