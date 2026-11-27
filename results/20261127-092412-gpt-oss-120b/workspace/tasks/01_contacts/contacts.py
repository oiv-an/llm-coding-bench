# contacts.py
# Автономное решение задачи 01: нормализация и дедупликация контактов
#
# Требования реализованы согласно README.md задачи.
# Функции:
#   normalize_name(s: str) -> str
#   normalize_phone(s: str) -> str
#   normalize_email(s: str) -> str
#   normalize_file(src: str, dst: str) -> None
# Запуск из консоли: python3 contacts.py input.csv output.csv

import sys
import csv
import re
from typing import List, Tuple, Dict

# ---------- Нормализация ----------

def normalize_name(s: str) -> str:
    """Привести имя к требуемому виду.

    - Убираем пробелы по краям, заменяем любые последовательности пробельных символов на один пробел.
    - Каждое слово начинается с заглавной буквы, остальные буквы — строчные.
    - Если слово состоит из частей, разделённых дефисом, каждая часть тоже приводится к формату "Заглавная+строчные".
    - Пустая строка остаётся пустой.
    """
    s = s.strip()
    if not s:
        return ""
    # Collapse whitespace to single space
    s = re.sub(r"\s+", " ", s)
    def cap_word(word: str) -> str:
        sub_parts = word.split('-')
        sub_parts = [p[:1].upper() + p[1:].lower() if p else "" for p in sub_parts]
        return "-".join(sub_parts)
    return " ".join(cap_word(w) for w in s.split(' '))

def normalize_phone(s: str) -> str:
    """Нормализовать телефон в формат +7XXXXXXXXXX или вернуть пустую строку.

    Правила:
    * Оставляем только цифры.
    * Если 11 цифр и первая 7 или 8 → +7 + последние 10 цифр.
    * Если 10 цифр и первая 9 → +7 + все 10 цифр.
    * Всё остальное → пустая строка.
    """
    digits = re.sub(r"\D", "", s)
    if len(digits) == 11 and digits[0] in ("7", "8"):
        return "+7" + digits[1:]
    if len(digits) == 10 and digits[0] == "9":
        return "+7" + digits
    return ""

def normalize_email(s: str) -> str:
    """Нормализовать email: убрать внешние пробелы, привести к нижнему регистру.
    Валидный адрес: одна символ @, без пробелов, непустая локальная часть, домен содержит хотя бы одну точку и не начинается/не заканчивается точкой.
    Если невалидный → пустая строка.
    """
    s = s.strip().lower()
    if not s:
        return ""
    # Должно быть ровно один '@'
    if s.count('@') != 1:
        return ""
    local, domain = s.split('@')
    if not local:
        return ""
    if ' ' in local or ' ' in domain:
        return ""
    if '.' not in domain:
        return ""
    if domain.startswith('.') or domain.endswith('.'):
        return ""
    return s

# ---------- Дедупликация ----------

class DSU:
    def __init__(self, n: int):
        self.parent = list(range(n))
        self.rank = [0] * n
    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x
    def union(self, a: int, b: int):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self.rank[ra] < self.rank[rb]:
            self.parent[ra] = rb
        elif self.rank[ra] > self.rank[rb]:
            self.parent[rb] = ra
        else:
            self.parent[rb] = ra
            self.rank[ra] += 1

def normalize_file(src: str, dst: str) -> None:
    """Читает CSV, нормализует записи, удаляет дубликаты и сохраняет результат.
    Порядок полей в CSV: name,phone,email.
    """
    with open(src, newline='', encoding='utf-8') as f_in:
        reader = csv.DictReader(f_in)
        rows: List[Dict[str, str]] = []
        for idx, row in enumerate(reader):
            name = normalize_name(row.get('name', '').strip())
            phone = normalize_phone(row.get('phone', '').strip())
            email = normalize_email(row.get('email', '').strip())
            # Если после нормализации телефон и email пусты, отбрасываем запись полностью
            if not phone and not email:
                continue
            rows.append({
                'orig_idx': idx,  # сохраняем исходный порядок
                'name': name,
                'phone': phone,
                'email': email,
            })

    n = len(rows)
    dsu = DSU(n)
    # Индексы по телефону и email для быстрого соединения
    phone_map: Dict[str, int] = {}
    email_map: Dict[str, int] = {}
    for i, r in enumerate(rows):
        if r['phone']:
            if r['phone'] in phone_map:
                dsu.union(i, phone_map[r['phone']])
            else:
                phone_map[r['phone']] = i
        if r['email']:
            if r['email'] in email_map:
                dsu.union(i, email_map[r['email']])
            else:
                email_map[r['email']] = i

    # Группируем индексы по корням
    groups: Dict[int, List[int]] = {}
    for i in range(n):
        root = dsu.find(i)
        groups.setdefault(root, []).append(i)

    merged: List[Tuple[str, str, str]] = []
    for members in groups.values():
        # Сортируем членов группы по оригинальному индексу (входной порядок)
        members.sort(key=lambda i: rows[i]['orig_idx'])
        name = ''
        phone = ''
        email = ''
        for i in members:
            r = rows[i]
            if not name and r['name']:
                name = r['name']
            if not phone and r['phone']:
                phone = r['phone']
            if not email and r['email']:
                email = r['email']
            if name and phone and email:
                break
        merged.append((name, phone, email))

    # Сортировка по name, затем phone, затем email (в обычном строковом порядке)
    merged.sort(key=lambda t: (t[0], t[1], t[2]))

    with open(dst, 'w', newline='', encoding='utf-8') as f_out:
        writer = csv.writer(f_out, lineterminator='\n')
        writer.writerow(['name', 'phone', 'email'])
        for name, phone, email in merged:
            writer.writerow([name, phone, email])

if __name__ == '__main__':
    if len(sys.argv) != 3:
        print('Usage: python3 contacts.py <input.csv> <output.csv>')
        sys.exit(1)
    src_path = sys.argv[1]
    dst_path = sys.argv[2]
    normalize_file(src_path, dst_path)
