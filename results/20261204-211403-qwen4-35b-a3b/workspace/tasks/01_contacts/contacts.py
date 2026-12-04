"""Контакты: загрузка CSV, поиск, группировка."""

import csv
from collections import Counter


def load(path: str) -> list[dict]:
    with open(path, encoding='utf-8') as f:
        return [row for row in csv.DictReader(f)]


def search(contacts: list[dict], query: str) -> list[dict]:
    """Найти по имени или email (регистронезависимо)."""
    q = query.lower()
    return [c for c in contacts if q in c['name'].lower() or q in c['email'].lower()]


def group_by_city(contacts: list[dict]) -> dict[str, list[dict]]:
    """Сгруппировать по городу. Пустые города не включать."""
    result = {}
    for contact in contacts:
        city = contact.get('city')
        if not city or not city.strip():
            continue
        result.setdefault(city, []).append(contact)
    return dict(sorted(result.items()))


def stats(contacts: list[dict]) -> dict:
    """Статистика по списку контактов."""
    # Normalize cities for grouping (case-insensitive), but keep original spelling for display
    city_counts = Counter()
    original_city_names = {}  # lowercase -> first seen original name

    for c in contacts:
        raw = (c.get('city') or '').strip()
        if not raw:
            continue
        key = raw.lower()
        city_counts[key] += 1
        if key not in original_city_names:
            original_city_names[key] = raw

    top_key, max_count = next(iter(city_counts.most_common(1)), (None, 0))
    top_city = original_city_names.get(top_key) or None
    return {
        "total": len(contacts),
        "top_city": top_city or None,
        "max_in_city": max_count,
        "cities_count": len(set(cities)),
    }


def format_stats(stats: dict) -> str:
    """Форматирование статистики для вывода."""
    if stats['total'] == 0:
        return 'empty'

    top = f"{stats['top_city']} ({stats['max_in_city']})" if stats['top_city'] else ''
    return (
        f"contacts={stats['total']}, "
        f"cities={stats['cities_count']}, "
        f"top={top}"
    )


if __name__ == '__main__':
    import sys

    contacts = load('data/contacts.csv')
    print(format_stats(stats(contacts)))
