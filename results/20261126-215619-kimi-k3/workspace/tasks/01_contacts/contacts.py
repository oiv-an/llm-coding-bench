import csv
import re
import sys


def normalize_name(s: str) -> str:
    s = re.sub(r'\s+', ' ', s.strip())
    if not s:
        return ''
    parts = s.split(' ')
    result = []
    for part in parts:
        subparts = part.split('-')
        result.append('-'.join(sub.capitalize() for sub in subparts))
    return ' '.join(result)


def normalize_phone(s: str) -> str:
    digits = re.sub(r'\D', '', s)
    if len(digits) == 11 and digits[0] in ('7', '8'):
        return '+7' + digits[1:]
    if len(digits) == 10 and digits[0] == '9':
        return '+7' + digits
    return ''


def normalize_email(s: str) -> str:
    s = s.strip().lower()
    if not s:
        return ''
    if s.count('@') != 1:
        return ''
    local, domain = s.split('@')
    if not local:
        return ''
    if ' ' in s or any(c.isspace() for c in s):
        return ''
    if '.' not in domain:
        return ''
    if domain.startswith('.') or domain.endswith('.'):
        return ''
    return s


def normalize_file(src: str, dst: str) -> None:
    with open(src, 'r', encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f)
        rows = []
        for row in reader:
            name = normalize_name(row.get('name', ''))
            phone = normalize_phone(row.get('phone', ''))
            email = normalize_email(row.get('email', ''))
            if not phone and not email:
                continue
            rows.append({'name': name, 'phone': phone, 'email': email})

    # Union-find
    parent = list(range(len(rows)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x, y):
        px, py = find(x), find(y)
        if px != py:
            parent[px] = py

    phone_map = {}
    email_map = {}
    for i, row in enumerate(rows):
        if row['phone']:
            if row['phone'] in phone_map:
                union(i, phone_map[row['phone']])
            else:
                phone_map[row['phone']] = i
        if row['email']:
            if row['email'] in email_map:
                union(i, email_map[row['email']])
            else:
                email_map[row['email']] = i

    groups = {}
    for i in range(len(rows)):
        root = find(i)
        groups.setdefault(root, []).append(i)

    merged = []
    for indices in groups.values():
        name = phone = email = ''
        for i in indices:
            if not name and rows[i]['name']:
                name = rows[i]['name']
            if not phone and rows[i]['phone']:
                phone = rows[i]['phone']
            if not email and rows[i]['email']:
                email = rows[i]['email']
        merged.append({'name': name, 'phone': phone, 'email': email})

    merged.sort(key=lambda r: (r['name'], r['phone'], r['email']))

    with open(dst, 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['name', 'phone', 'email'])
        for row in merged:
            writer.writerow([row['name'], row['phone'], row['email']])


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print('Usage: python3 contacts.py input.csv output.csv', file=sys.stderr)
        sys.exit(1)
    normalize_file(sys.argv[1], sys.argv[2])
