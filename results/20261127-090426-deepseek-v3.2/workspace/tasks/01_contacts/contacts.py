#!/usr/bin/env python3
"""
Нормализация и дедупликация контактов.
"""

import csv
import re
import sys
from typing import List, Tuple, Dict, Set


def normalize_name(s: str) -> str:
    """Нормализация имени."""
    s = s.strip()
    # несколько пробельных символов подряд заменить одним пробелом
    s = re.sub(r'\s+', ' ', s)
    if not s:
        return s
    # каждое слово: первая заглавная, остальные строчные
    # части слова через дефис — тоже с заглавной
    words = s.split()
    result = []
    for w in words:
        # обрабатываем дефисные части
        if '-' in w:
            parts = w.split('-')
            parts = [p.capitalize() for p in parts]
            w = '-'.join(parts)
        else:
            w = w.capitalize()
        result.append(w)
    return ' '.join(result)


def normalize_phone(s: str) -> str:
    """Нормализация телефона."""
    digits = ''.join(ch for ch in s if ch.isdigit())
    if len(digits) == 11 and digits[0] in ('7', '8'):
        # 11 цифр, первая 7 или 8 → +7 и последние 10 цифр
        return '+7' + digits[1:]
    if len(digits) == 10 and digits[0] == '9':
        # 10 цифр, первая 9 → +7 и эти 10 цифр
        return '+7' + digits
    # всё остальное → пустая строка
    return ''


def normalize_email(s: str) -> str:
    """Нормализация email."""
    s = s.strip().lower()
    if not s:
        return ''
    # проверим корректность адреса
    # ровно один @
    parts = s.split('@')
    if len(parts) != 2:
        return ''
    local, domain = parts
    if not local or not domain:
        return ''
    # нет пробелов внутри
    if ' ' in s:
        return ''
    # доменная часть содержит точку, не начинается и не заканчивается точкой
    if '.' not in domain:
        return ''
    if domain.startswith('.') or domain.endswith('.'):
        return ''
    # локальная и доменная части не пустые
    return s


def normalize_row(row: Dict[str, str]) -> Tuple[str, str, str]:
    """Нормализация строки CSV."""
    name = normalize_name(row['name'])
    phone = normalize_phone(row['phone'])
    email = normalize_email(row['email'])
    return name, phone, email


def find_connected_components(records: List[Tuple[str, str, str]]) -> List[List[int]]:
    """Построение компонент связности по телефону или email."""
    n = len(records)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    # индексы по телефону и email
    phone_to_idx: Dict[str, List[int]] = {}
    email_to_idx: Dict[str, List[int]] = {}

    for i, (_, phone, email) in enumerate(records):
        if phone:
            phone_to_idx.setdefault(phone, []).append(i)
        if email:
            email_to_idx.setdefault(email, []).append(i)

    # объединить индексы с общим телефоном
    for indices in phone_to_idx.values():
        first = indices[0]
        for idx in indices[1:]:
            union(first, idx)

    # объединить индексы с общим email
    for indices in email_to_idx.values():
        first = indices[0]
        for idx in indices[1:]:
            union(first, idx)

    # сгруппировать по корню
    groups: Dict[int, List[int]] = {}
    for i in range(n):
        root = find(i)
        groups.setdefault(root, []).append(i)

    return list(groups.values())


def merge_group(indices: List[int], records: List[Tuple[str, str, str]]) -> Tuple[str, str, str]:
    """Слияние группы контактов."""
    name = ''
    phone = ''
    email = ''
    # первая по порядку во входном файле запись группы, где поле непустое
    for idx in indices:
        n, p, e = records[idx]
        if name == '' and n != '':
            name = n
        if phone == '' and p != '':
            phone = p
        if email == '' and e != '':
            email = e
    return name, phone, email


def normalize_file(src: str, dst: str) -> None:
    """Основная функция: чтение, нормализация, дедупликация, запись."""
    rows: List[Dict[str, str]] = []
    with open(src, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)

    # нормализация и фильтрация строк, где телефон и email пустые после нормализации
    normalized = []
    original_rows = []  # сохраним исходные строки для порядкового слияния
    for row in rows:
        name, phone, email = normalize_row(row)
        if phone == '' and email == '':
            continue
        normalized.append((name, phone, email))
        original_rows.append(row)

    # дедупликация
    groups = find_connected_components(normalized)

    merged_contacts = []
    for group_indices in groups:
        # отсортировать индексы по порядку в исходном файле (они уже в порядке)
        # слияние
        name, phone, email = merge_group(group_indices, normalized)
        merged_contacts.append((name, phone, email))

    # сортировка по name, phone, email
    merged_contacts.sort(key=lambda x: (x[0], x[1], x[2]))

    # запись
    with open(dst, 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['name', 'phone', 'email'])
        for name, phone, email in merged_contacts:
            writer.writerow([name, phone, email])


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print('Usage: python3 contacts.py input.csv output.csv')
        sys.exit(1)
    normalize_file(sys.argv[1], sys.argv[2])