#!/usr/bin/env python3
"""Normalize and deduplicate contacts from a CSV file."""

import csv
import re
import sys


def normalize_name(s: str) -> str:
    words = s.split()
    result = []
    for word in words:
        parts = []
        for part in word.split("-"):
            if part:
                parts.append(part[:1].upper() + part[1:].lower())
            else:
                parts.append("")
        result.append("-".join(parts))
    return " ".join(result)


def normalize_phone(s: str) -> str:
    digits = re.sub(r"\D", "", s)
    if len(digits) == 11 and digits[0] in ("7", "8"):
        return "+7" + digits[-10:]
    if len(digits) == 10 and digits[0] == "9":
        return "+7" + digits
    return ""


def normalize_email(s: str) -> str:
    email = s.strip().lower()
    if email.count("@") != 1:
        return ""
    if any(ch.isspace() for ch in email):
        return ""
    local, domain = email.split("@")
    if not local:
        return ""
    if "." not in domain:
        return ""
    if domain.startswith(".") or domain.endswith("."):
        return ""
    return email


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def normalize_file(src: str, dst: str) -> None:
    with open(src, encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if header != ["name", "phone", "email"]:
            raise ValueError("unexpected CSV header")
        records = []
        for row in reader:
            if not row:
                continue
            row = (row + [""] * 3)[:3]
            name = normalize_name(row[0])
            phone = normalize_phone(row[1])
            email = normalize_email(row[2])
            if not phone and not email:
                continue
            records.append([name, phone, email])

    uf = _UnionFind(len(records))
    by_phone = {}
    by_email = {}
    for i, (_, phone, email) in enumerate(records):
        if phone:
            if phone in by_phone:
                uf.union(i, by_phone[phone])
            else:
                by_phone[phone] = i
        if email:
            if email in by_email:
                uf.union(i, by_email[email])
            else:
                by_email[email] = i

    groups = {}
    for i in range(len(records)):
        groups.setdefault(uf.find(i), []).append(i)

    merged = []
    for indices in groups.values():
        contact = ["", "", ""]
        for i in sorted(indices):
            for field in range(3):
                if not contact[field] and records[i][field]:
                    contact[field] = records[i][field]
        merged.append(tuple(contact))

    merged.sort()

    with open(dst, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["name", "phone", "email"])
        writer.writerows(merged)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(f"Usage: {sys.argv[0]} input.csv output.csv", file=sys.stderr)
        sys.exit(1)
    normalize_file(sys.argv[1], sys.argv[2])