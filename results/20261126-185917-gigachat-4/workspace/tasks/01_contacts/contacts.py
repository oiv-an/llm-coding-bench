#!/usr/bin/env python3
import csv
import re
import sys


def normalize_name(s: str) -> str:
    if not s:
        return ""
    s = re.sub(r"\s+", " ", s.strip())
    parts = s.split(" ")
    out = []
    for part in parts:
        if not part:
            continue
        sub = [p.capitalize() for p in part.split("-")]
        out.append("-".join(sub))
    return " ".join(out)


def normalize_phone(s: str) -> str:
    if not s:
        return ""
    digits = re.sub(r"\D", "", s)
    if len(digits) == 11 and digits[0] in ("7", "8"):
        return "+7" + digits[1:]
    if len(digits) == 10 and digits[0] == "9":
        return "+7" + digits
    return ""


def normalize_email(s: str) -> str:
    if not s:
        return ""
    s = s.strip().lower()
    if " " in s or s.count("@") != 1:
        return ""
    local, domain = s.split("@", 1)
    if not local or not domain:
        return ""
    if "." not in domain:
        return ""
    if domain.startswith(".") or domain.endswith("."):
        return ""
    return s


def _read_rows(src: str):
    with open(src, "r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        rows = [row for row in reader if row]
    return rows


def _write_rows(dst: str, rows):
    with open(dst, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["name", "phone", "email"])
        for row in rows:
            writer.writerow(row)


def normalize_file(src: str, dst: str) -> None:
    rows = _read_rows(src)
    normalized = []
    for row in rows:
        name = normalize_name(row[0]) if len(row) > 0 else ""
        phone = normalize_phone(row[1]) if len(row) > 1 else ""
        email = normalize_email(row[2]) if len(row) > 2 else ""
        if not phone and not email:
            continue
        normalized.append([name, phone, email])

    parent = list(range(len(normalized)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i in range(len(normalized)):
        for j in range(i + 1, len(normalized)):
            if normalized[i][1] and normalized[i][1] == normalized[j][1]:
                union(i, j)
            elif normalized[i][2] and normalized[i][2] == normalized[j][2]:
                union(i, j)

    groups = {}
    order = {}
    for idx in range(len(normalized)):
        root = find(idx)
        if root not in groups:
            groups[root] = []
            order[root] = len(order)
        groups[root].append(idx)

    merged = []
    for root, indices in groups.items():
        name = ""
        phone = ""
        email = ""
        for idx in sorted(indices):
            if not name and normalized[idx][0]:
                name = normalized[idx][0]
            if not phone and normalized[idx][1]:
                phone = normalized[idx][1]
            if not email and normalized[idx][2]:
                email = normalized[idx][2]
        merged.append([name, phone, email])

    merged.sort(key=lambda r: (r[0], r[1], r[2]))
    _write_rows(dst, merged)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python3 contacts.py input.csv output.csv")
    normalize_file(sys.argv[1], sys.argv[2])
