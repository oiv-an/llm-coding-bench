import json
import os
import subprocess
import sys
from report import build_report


def test_sample_data_and_cli():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    orders_path = os.path.join(base_dir, "data", "orders.json")
    rates_path = os.path.join(base_dir, "data", "rates.json")

    with open(orders_path, "r", encoding="utf-8") as f:
        orders = json.load(f)
    with open(rates_path, "r", encoding="utf-8") as f:
        rates = json.load(f)

    res = build_report(orders, rates)
    expected = {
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
    assert res == expected, f"Got:\n{json.dumps(res, ensure_ascii=False, indent=2)}"

    # CLI test
    proc = subprocess.run(
        [sys.executable, os.path.join(base_dir, "report.py"), orders_path, rates_path],
        capture_output=True,
        text=True,
        check=True,
    )
    cli_res = json.loads(proc.stdout)
    assert cli_res == expected


def test_edge_cases():
    # Empty
    assert build_report([], {"RUB": 1}) == {
        "days": [],
        "total_revenue": "0.00",
        "total_refunds": "0.00",
        "net": "0.00",
        "top_customers": [],
        "skipped": [],
    }

    # Float precision 0.1 + 0.2 == 0.30, ROUND_HALF_UP (0.025 -> 0.03), tie-breaking top_customers, >3 customers
    orders = [
        {
            "id": "1",
            "created_at": "2026-01-01T00:00:00Z",
            "customer": "Борис",
            "currency": "RUB",
            "status": "paid",
            "items": [{"sku": "a", "qty": 1, "price": 0.1}, {"sku": "b", "qty": 1, "price": 0.2}],
        },
        {
            "id": "2",
            "created_at": "2026-01-01T00:00:00Z",
            "customer": "Анна",
            "currency": "RUB",
            "status": "paid",
            "items": [{"sku": "a", "qty": 1, "price": "0.30"}],
        },
        {
            "id": "3",
            "created_at": "2026-01-01T00:00:00Z",
            "customer": "Виктор",
            "currency": "RUB",
            "status": "paid",
            "items": [{"sku": "a", "qty": 1, "price": "0.025"}],
        },
        {
            "id": "4",
            "created_at": "2026-01-01T00:00:00Z",
            "customer": "Глеб",
            "currency": "RUB",
            "status": "paid",
            "items": [{"sku": "a", "qty": 1, "price": "0.025"}],
        },
        # Cancelled with unknown currency should NOT go to skipped
        {
            "id": "5",
            "created_at": "2026-01-01T00:00:00Z",
            "customer": "Ктото",
            "currency": "NOPE",
            "status": "cancelled",
            "items": [{"sku": "a", "qty": 1, "price": "100"}],
        },
        # Refunded only on a separate day
        {
            "id": "6",
            "created_at": "2026-01-02T00:00:00Z",
            "customer": "Дмитрий",
            "currency": "RUB",
            "status": "refunded",
            "items": [{"sku": "a", "qty": 1, "price": "10"}],
        },
        # Percent discount > 100 and < 0
        {
            "id": "7",
            "created_at": "2026-01-03T00:00:00Z",
            "customer": "Елена",
            "currency": "RUB",
            "status": "paid",
            "items": [{"sku": "a", "qty": 1, "price": "50"}],
            "discount": {"type": "percent", "value": "120"},
        },
        {
            "id": "8",
            "created_at": "2026-01-03T00:00:00Z",
            "customer": "Женя",
            "currency": "RUB",
            "status": "paid",
            "items": [{"sku": "a", "qty": 1, "price": "50"}],
            "discount": {"type": "percent", "value": "-10"},
        },
    ]
    res = build_report(orders, {"RUB": "1"})
    assert res["skipped"] == []
    assert res["days"] == [
        {"date": "2026-01-01", "orders": 4, "revenue": "0.66", "refunds": "0.00"},
        {"date": "2026-01-02", "orders": 0, "revenue": "0.00", "refunds": "10.00"},
        {"date": "2026-01-03", "orders": 2, "revenue": "50.00", "refunds": "0.00"},
    ]
    # Top 3: женя (50.00), анна (0.30), борис (0.30) — tie between анна & борис sorted asc
    assert res["top_customers"] == [
        {"customer": "женя", "net": "50.00"},
        {"customer": "анна", "net": "0.30"},
        {"customer": "борис", "net": "0.30"},
    ]
    assert res["total_revenue"] == "50.66"
    assert res["total_refunds"] == "10.00"
    assert res["net"] == "40.66"


if __name__ == "__main__":
    test_sample_data_and_cli()
    test_edge_cases()
    print("Task 03: ALL TESTS PASSED")
