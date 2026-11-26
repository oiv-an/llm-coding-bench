import json
import os
import subprocess
import sys

from _h import check, eq, fatal, finish, load_module, task_dir

try:
    m = load_module("report.py", "report_under_test")
except Exception as e:  # noqa: BLE001
    fatal(f"import report.py failed: {e}", 1)

D = os.path.join(task_dir(), "data")
orders = json.load(open(os.path.join(D, "orders.json"), encoding="utf-8"))
rates = json.load(open(os.path.join(D, "rates.json"), encoding="utf-8"))

EXP = {
    "days": [
        {"date": "2026-03-01", "orders": 2, "revenue": "0.50", "refunds": "0.00"},
        {"date": "2026-03-02", "orders": 2, "revenue": "1763.88", "refunds": "5005.50"},
        {"date": "2026-03-03", "orders": 1, "revenue": "875.44", "refunds": "0.00"},
    ],
    "total_revenue": "2639.82",
    "total_refunds": "5005.50",
    "net": "-2365.68",
    "top_customers": [
        {"customer": "иванов", "net": "1671.11"},
        {"customer": "кузнецова", "net": "875.44"},
        {"customer": "смирнов", "net": "93.27"},
    ],
    "skipped": ["A-5", "A-9"],
}
# NB: days 2026-03-01 has A-2 (RUB 0.50) and A-1? A-1 22:30Z = 01:30 MSK on 03-02.
r = None
try:
    r = m.build_report(orders, rates)
except Exception as e:  # noqa: BLE001
    r = e

for key in ["days", "total_revenue", "total_refunds", "net", "top_customers", "skipped"]:
    check(f"sample {key}", lambda k=key: eq(r[k], EXP[k]) if isinstance(r, dict) else f"error {r!r}")


def cli():
    p = subprocess.run([sys.executable, os.path.join(task_dir(), "report.py"),
                        os.path.join(D, "orders.json"), os.path.join(D, "rates.json")],
                       capture_output=True, text=True, timeout=20)
    return eq(json.loads(p.stdout), EXP)


check("CLI output", cli)


def o(i, ts, cust, cur, st, items, disc=None):
    d = {"id": i, "created_at": ts, "customer": cust, "currency": cur, "status": st, "items": items}
    if disc is not None:
        d["discount"] = disc
    return d


def br(orders_, rates_):
    return m.build_report(orders_, rates_)


# exact decimal: 0.1 * 3 + 0.2 as JSON floats
check("float precision", lambda: eq(br([o("1", "2026-01-01T00:00:00Z", "a", "RUB", "paid",
                                          [{"qty": 3, "price": 0.1}, {"qty": 1, "price": 0.2}])],
                                        {"RUB": 1})["total_revenue"], "0.50"))
# half up after conversion: 1.005 USD * 1 = 1.005 -> 1.01
check("half up", lambda: eq(br([o("1", "2026-01-01T00:00:00Z", "a", "USD", "paid",
                                   [{"qty": 1, "price": "1.005"}])], {"USD": "1"})["total_revenue"], "1.01"))
# rounding per order, not on sum: 2 orders * 0.005 -> 0.01 + 0.01 = 0.02
check("round per order", lambda: eq(br([
    o("1", "2026-01-01T00:00:00Z", "a", "RUB", "paid", [{"qty": 1, "price": "0.005"}]),
    o("2", "2026-01-01T00:00:00Z", "a", "RUB", "paid", [{"qty": 1, "price": "0.005"}]),
], {"RUB": 1})["total_revenue"], "0.02"))
# MSK boundary: 20:59:59Z -> 23:59:59 same day; 21:00:00Z -> next day
check("msk boundary", lambda: eq([d["date"] for d in br([
    o("1", "2026-01-01T20:59:59Z", "a", "RUB", "paid", [{"qty": 1, "price": 1}]),
    o("2", "2026-01-01T21:00:00Z", "a", "RUB", "paid", [{"qty": 1, "price": 1}]),
    o("3", "2026-01-02T02:30:00+05:30", "a", "RUB", "paid", [{"qty": 1, "price": 1}]),
    o("4", "2025-12-31T21:30:00", "a", "RUB", "paid", [{"qty": 1, "price": 1}]),
], {"RUB": 1})["days"]], ["2026-01-01", "2026-01-02"]))
# discounts clamp
check("fixed discount > subtotal", lambda: eq(br([o("1", "2026-01-01T00:00:00Z", "a", "RUB", "paid",
                                                    [{"qty": 1, "price": 10}], {"type": "fixed", "value": 50})],
                                                  {"RUB": 1})["total_revenue"], "0.00"))
check("negative fixed discount", lambda: eq(br([o("1", "2026-01-01T00:00:00Z", "a", "RUB", "paid",
                                                  [{"qty": 1, "price": 10}], {"type": "fixed", "value": "-5"})],
                                                {"RUB": 1})["total_revenue"], "10.00"))
check("percent >100", lambda: eq(br([o("1", "2026-01-01T00:00:00Z", "a", "RUB", "paid",
                                       [{"qty": 1, "price": 10}], {"type": "percent", "value": 150})],
                                     {"RUB": 1})["total_revenue"], "0.00"))
check("null discount", lambda: eq(br([o("1", "2026-01-01T00:00:00Z", "a", "RUB", "paid",
                                       [{"qty": 2, "price": "7.5"}], None) | {"discount": None}],
                                     {"RUB": 1})["total_revenue"], "15.00"))
# refunds not counted in orders; negative net formatting
r2 = None


def _refund_case():
    rr = br([
        o("1", "2026-01-01T10:00:00Z", "Клиент", "RUB", "refunded", [{"qty": 1, "price": "15.3"}]),
        o("2", "2026-01-01T10:00:00Z", "клиент ", "RUB", "draft", [{"qty": 1, "price": "100"}]),
    ], {"RUB": "1"})
    return eq((rr["days"], rr["net"], rr["top_customers"], rr["skipped"]),
              ([{"date": "2026-01-01", "orders": 0, "revenue": "0.00", "refunds": "15.30"}], "-15.30", [], []))


check("refund only", _refund_case)


def _top_ties():
    os_ = [o(str(i), "2026-01-01T00:00:00Z", c, "RUB", "paid", [{"qty": 1, "price": p}])
           for i, (c, p) in enumerate([("в", 10), ("б", 10), ("а", 5), ("г", 10), ("д", 1)])]
    return eq([t["customer"] for t in br(os_, {"RUB": 1})["top_customers"]], ["б", "в", "г"])


check("top customers ties", _top_ties)
check("empty", lambda: eq(br([], {"RUB": 1}), {"days": [], "total_revenue": "0.00", "total_refunds": "0.00",
                                              "net": "0.00", "top_customers": [], "skipped": []}))
check("cancelled with unknown currency not skipped", lambda: eq(br([
    o("1", "2026-01-01T00:00:00Z", "a", "ZZZ", "cancelled", [{"qty": 1, "price": 1}]),
    o("2", "2026-01-01T00:00:00Z", "a", "ZZZ", "paid", [{"qty": 1, "price": 1}]),
], {"RUB": 1})["skipped"], ["2"]))
check("rate as float", lambda: eq(br([o("1", "2026-01-01T00:00:00Z", "a", "EUR", "paid",
                                        [{"qty": 3, "price": "33.33"}])], {"EUR": 100.1})["total_revenue"],
                                  "10009.00"))
finish()
