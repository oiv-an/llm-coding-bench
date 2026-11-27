#!/usr/bin/env python3
"""Normalize and deduplicate contacts from a CSV file."""

import csv
import re
import sys


def normalize_name(s: str) -> str:
    words = re.sub(r"\s+", " ", s.strip())
    return " ".join("-".join(part[:1].upper() + part[1:].lower() for part in word.split("-")) for word in words.split(" ")) if words else ""


def normalize_phone(s: str) -> str:
    digits = "".join(ch for ch in s if ch in "0123456789")
    if len(digits) == 11 and digits[0] in "78":
        return "+7" + digits[-10:]
    if len(digits) == 10 and digits[0] == "9":
        return "+7" + digits
    return ""


def normalize_email(s: str) -> str:
    email = s.strip().lower()
    if email.count("@") != 1 or any(ch.isspace() for ch in email):
        return ""
    local, domain = email.split("@")
    if not local or "." not in domain or domain.startswith(".") or domain.endswith("."):
        return ""
    return email


def normalize_file(src: str, dst: str) -> None:
    records = []
    with open(src, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            record = {
                "name": normalize_name(row.get("name") or ""),
                "phone": normalize_phone(row.get("phone") or ""),
                "email": normalize_email(row.get("email") or ""),
            }
            if record["phone"] or record["email"]:
                records.append(record)

    parent = list(range(len(records)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    seen = {}
    for i, record in enumerate(records):
        for field in ("phone", "email"):
            value = record[field]
            if value:
                if value in seen:
                    union(i, seen[value])
                else:
                    seen[value] = i

    groups = {}
    for i, record in enumerate(records):
        groups.setdefault(find(i), []).append(record)

    merged = []
    for group in groups.values():
        merged.append({field: next((r[field] for r in group if r[field]), "") for field in ("name", "phone", "email")})
    merged.sort(key=lambda r: (r["name"], r["phone"], r["email"]))

    with open(dst, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["name", "phone", "email"])
        writer.writerows([[r["name"], r["phone"], r["email"]] for r in merged])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python3 contacts.py input.csv output.csv")
    normalize_file(sys.argv[1], sys.argv[2])
