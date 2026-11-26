"""Orders report builder."""
import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

MSK = timezone(timedelta(hours=3))
CENT = Decimal("0.01")


def _dec(v) -> Decimal:
    if v is None:
        return Decimal(0)
    if isinstance(v, Decimal):
        return v
    if isinstance(v, bool):
        return Decimal(int(v))
    if isinstance(v, int):
        return Decimal(v)
    if isinstance(v, float):
        # repr() gives the shortest decimal representation of the JSON number
        return Decimal(repr(v))
    return Decimal(str(v).strip())


def _fmt(d: Decimal) -> str:
    q = d.quantize(CENT, rounding=ROUND_HALF_UP)
    if q == 0:
        q = Decimal("0.00")
    return f"{q:.2f}"


def _parse_dt(s: str) -> datetime:
    s = str(s).strip()
    if s.endswith("Z") or s.endswith("z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def build_report(orders: list, rates: dict) -> dict:
    rates_d = {k: _dec(v) for k, v in (rates or {}).items()}
    days = {}
    customers = {}
    skipped = []
    total_rev = Decimal(0)
    total_ref = Decimal(0)

    for order in orders or []:
        status = order.get("status")
        if status not in ("paid", "refunded"):
            continue
        currency = order.get("currency")
        if currency not in rates_d:
            skipped.append(order.get("id"))
            continue
        rate = rates_d[currency]

        subtotal = Decimal(0)
        for item in order.get("items") or []:
            subtotal += int(item.get("qty", 0)) * _dec(item.get("price"))

        discount = Decimal(0)
        disc = order.get("discount")
        if disc:
            dtype = disc.get("type")
            val = _dec(disc.get("value"))
            if dtype == "percent":
                discount = subtotal * val / Decimal(100)
            elif dtype == "fixed":
                discount = val
        if discount > subtotal:
            discount = subtotal
        if discount < 0:
            discount = Decimal(0)

        total = ((subtotal - discount) * rate).quantize(CENT, rounding=ROUND_HALF_UP)

        day = _parse_dt(order.get("created_at")).astimezone(MSK).date().isoformat()
        rec = days.setdefault(day, {"orders": 0, "revenue": Decimal(0), "refunds": Decimal(0)})
        cust = str(order.get("customer") or "").strip().lower()

        if status == "paid":
            rec["orders"] += 1
            rec["revenue"] += total
            total_rev += total
            customers[cust] = customers.get(cust, Decimal(0)) + total
        else:
            rec["refunds"] += total
            total_ref += total
            customers[cust] = customers.get(cust, Decimal(0)) - total

    days_out = [
        {
            "date": d,
            "orders": days[d]["orders"],
            "revenue": _fmt(days[d]["revenue"]),
            "refunds": _fmt(days[d]["refunds"]),
        }
        for d in sorted(days)
    ]
    top = sorted(
        ((c, n) for c, n in customers.items() if n > 0),
        key=lambda x: (-x[1], x[0]),
    )[:3]
    return {
        "days": days_out,
        "total_revenue": _fmt(total_rev),
        "total_refunds": _fmt(total_ref),
        "net": _fmt(total_rev - total_ref),
        "top_customers": [{"customer": c, "net": _fmt(n)} for c, n in top],
        "skipped": skipped,
    }


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: python3 report.py orders.json rates.json", file=sys.stderr)
        return 2
    with open(argv[0], encoding="utf-8") as f:
        orders = json.load(f, parse_float=Decimal)
    with open(argv[1], encoding="utf-8") as f:
        rates = json.load(f, parse_float=Decimal)
    print(json.dumps(build_report(orders, rates), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
