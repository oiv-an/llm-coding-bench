import json
import sys
from datetime import datetime, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
MSK = timezone(timedelta(hours=3))


def _to_decimal(value):
    if isinstance(value, Decimal):
        return value
    if isinstance(value, str):
        return Decimal(value.strip())
    if isinstance(value, bool):
        raise ValueError("bool not allowed")
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        # JSON numbers parsed by json.load as float/int; spec says treat by decimal
        # representation. json with parse_float=Decimal used in main; for direct
        # calls, use repr to preserve shortest decimal.
        return Decimal(repr(value))
    raise ValueError(f"unsupported numeric type: {type(value)}")


def _fmt(d):
    return str(d.quantize(CENT, rounding=ROUND_HALF_UP))


def _parse_date_msk(created_at):
    s = created_at.strip()
    if s.endswith("Z"):
        dt = datetime.fromisoformat(s[:-1] + "+00:00")
    else:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(MSK).date().isoformat()


def build_report(orders: list, rates: dict) -> dict:
    # Pre-convert rates
    rate_map = {}
    for k, v in rates.items():
        rate_map[k] = _to_decimal(v)

    days_map = {}  # date -> [orders_count, revenue Decimal, refunds Decimal]
    skipped = []
    total_revenue = Decimal("0")
    total_refunds = Decimal("0")
    per_customer = {}  # customer -> net Decimal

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
            qty = item.get("qty", 0)
            price = _to_decimal(item.get("price"))
            subtotal += Decimal(qty) * price
        discount_amt = Decimal("0")
        discount = order.get("discount")
        if discount:
            dtype = discount.get("type")
            dval = _to_decimal(discount.get("value"))
            if dtype == "percent":
                discount_amt = subtotal * dval / Decimal("100")
            elif dtype == "fixed":
                discount_amt = dval
            else:
                discount_amt = Decimal("0")
        if discount_amt > subtotal:
            discount_amt = subtotal
        if discount_amt < 0:
            discount_amt = Decimal("0")
        total_rub = ((subtotal - discount_amt) * rate_map[currency]).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
        date_str = _parse_date_msk(order.get("created_at"))
        entry = days_map.setdefault(date_str, [0, Decimal("0"), Decimal("0")])
        customer = (order.get("customer") or "").strip().lower()
        if status == "paid":
            entry[0] += 1
            entry[1] += total_rub
            total_revenue += total_rub
            per_customer[customer] = per_customer.get(customer, Decimal("0")) + total_rub
        else:  # refunded
            entry[2] += total_rub
            total_refunds += total_rub
            per_customer[customer] = per_customer.get(customer, Decimal("0")) - total_rub

    days = [
        {
            "date": d,
            "orders": v[0],
            "revenue": _fmt(v[1]),
            "refunds": _fmt(v[2]),
        }
        for d, v in sorted(days_map.items())
    ]
    top = [
        {"customer": c, "net": _fmt(net)}
        for c, net in sorted(
            ((c, net) for c, net in per_customer.items() if net > 0),
            key=lambda kv: (-kv[1], kv[0]),
        )[:3]
    ]
    return {
        "days": days,
        "total_revenue": _fmt(total_revenue),
        "total_refunds": _fmt(total_refunds),
        "net": _fmt(total_revenue - total_refunds),
        "top_customers": top,
        "skipped": skipped,
    }


def main(argv):
    if len(argv) != 2:
        print(f"Usage: {argv[0] if argv else 'report.py'} orders.json rates.json", file=sys.stderr)
        sys.exit(1)
    with open(argv[0], encoding="utf-8") as f:
        orders = json.load(f, parse_float=Decimal)
    with open(argv[1], encoding="utf-8") as f:
        rates = json.load(f, parse_float=Decimal)
    # rates values may be Decimal or str; _to_decimal handles both.
    result = build_report(orders, rates)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
