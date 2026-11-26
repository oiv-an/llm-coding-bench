import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP


def _dec(x):
    if isinstance(x, bool):
        raise TypeError
    if isinstance(x, Decimal):
        return x
    if isinstance(x, (int,)):
        return Decimal(str(x))
    if isinstance(x, float):
        return Decimal(str(x))
    if isinstance(x, str):
        return Decimal(x.strip())
    # fallback for numbers
    return Decimal(str(x))


def build_report(orders, rates):
    rates_dec = {k: _dec(v) for k, v in rates.items()}

    days = {}  # date_str -> {orders, revenue (Decimal), refunds (Decimal)}
    customers = {}  # name -> {revenue, refunds}
    skipped = []
    total_revenue = Decimal("0")
    total_refunds = Decimal("0")

    for o in orders:
        status = o.get("status")
        if status not in ("paid", "refunded"):
            continue
        cur = o["currency"]
        if cur not in rates_dec:
            skipped.append(o["id"])
            continue
        rate = rates_dec[cur]

        subtotal = Decimal("0")
        for it in o.get("items", []):
            subtotal += _dec(it["qty"]) * _dec(it["price"])

        discount_obj = o.get("discount")
        discount = Decimal("0")
        if discount_obj:
            dtype = discount_obj["type"]
            val = _dec(discount_obj["value"])
            if dtype == "percent":
                discount = subtotal * val / Decimal(100)
            elif dtype == "fixed":
                discount = val
        # clamp
        if discount < 0:
            discount = Decimal("0")
        if discount > subtotal:
            discount = subtotal

        total = (subtotal - discount) * rate
        total = total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        # Moscow date
        created = o["created_at"]
        dt = _parse_dt(created)
        moscow = dt.astimezone(timezone(timedelta(hours=3)))
        date_str = moscow.strftime("%Y-%m-%d")

        cust = o.get("customer", "")
        cust = cust.strip().lower()

        if date_str not in days:
            days[date_str] = {"orders": 0, "revenue": Decimal("0"), "refunds": Decimal("0")}
        if status == "paid":
            days[date_str]["orders"] += 1
            days[date_str]["revenue"] += total
            total_revenue += total
            customers.setdefault(cust, {"revenue": Decimal("0"), "refunds": Decimal("0")})
            customers[cust]["revenue"] += total
        else:
            days[date_str]["refunds"] += total
            total_refunds += total
            customers.setdefault(cust, {"revenue": Decimal("0"), "refunds": Decimal("0")})
            customers[cust]["refunds"] += total

    def fmt(x):
        return f"{x:.2f}"

    days_list = []
    for date in sorted(days.keys()):
        d = days[date]
        days_list.append({
            "date": date,
            "orders": d["orders"],
            "revenue": fmt(d["revenue"]),
            "refunds": fmt(d["refunds"]),
        })

    # top customers
    cust_list = []
    for c, v in customers.items():
        net = v["revenue"] - v["refunds"]
        if net > 0:
            cust_list.append((c, net))
    cust_list.sort(key=lambda x: (-x[1], x[0]))
    # but -Decimal works? sort by net desc then name asc
    cust_list.sort(key=lambda x: x[0])
    cust_list.sort(key=lambda x: x[1], reverse=True)
    top = []
    for c, net in cust_list[:3]:
        top.append({"customer": c, "net": fmt(net)})

    net_total = total_revenue - total_refunds
    result = {
        "days": days_list,
        "total_revenue": fmt(total_revenue),
        "total_refunds": fmt(total_refunds),
        "net": fmt(net_total),
        "top_customers": top,
        "skipped": skipped,
    }
    return result


def _parse_dt(s):
    s = s.strip()
    if s.endswith("Z"):
        s2 = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s2)
    else:
        dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        orders = json.load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        rates = json.load(f)
    result = build_report(orders, rates)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
