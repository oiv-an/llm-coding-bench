#!/usr/bin/env python3
import csv
import re
import sys
from typing import List, Dict


def normalize_name(s: str) -> str:
    if not s:
        return ""
    s = re.sub(r"\s+", " ", s.strip())
    words = []
    for word in s.split(" "):
        parts = word.split("-")
        parts = [p.capitalize() for p in parts if p != ""]
        words.append("-".join(parts))
    return " ".join(words)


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
    if " " in s:
        return ""
    if s.count("@") != 1:
        return ""
    local, domain = s.split("@", 1)
    if not local:
        return ""
    if "." not in domain:
        return ""
    if domain.startswith(".") or domain.endswith("."):
        return ""
    return s


def _find_groups(records: List[Dict]) -> List[List[int]]:
    parent = list(range(len(records)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    phones = {}
    emails = {}
    for i, r in enumerate(records):
        p = r["phone"]
        e = r["email"]
        if p:
            if p in phones:
                union(i, phones[p])
            else:
                phones[p] = i
        if e:
            if e in emails:
                union(i, emails[e])
            else:
                emails[e] = i

    groups = {}
    for i in range(len(records)):
        root = find(i)
        groups.setdefault(root, []).append(i)
    return list(groups.values())


def normalize_file(src: str, dst: str) -> None:
    with open(src, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    records = []
    for row in rows:
        name = normalize_name(row.get("name", ""))
        phone = normalize_phone(row.get("phone", ""))
        email = normalize_email(row.get("email", ""))
        if not phone and not email:
            continue
        records.append({"name": name, "phone": phone, "email": email})

    groups = _find_groups(records)

    merged = []
    for group in groups:
        base = {"name": "", "phone": "", "email": ""}
        for idx in group:
            r = records[idx]
            for field in ("name", "phone", "email"):
                if not base[field] and r[field]:
                    base[field] = r[field]
        merged.append(base)

    merged.sort(key=lambda r: (r["name"], r["phone"], r["email"]))

    with open(dst, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["name", "phone", "email"])
        for r in merged:
            writer.writerow([r["name"], r["phone"], r["email"]])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: python3 contacts.py input.csv output.csv", file=sys.stderr)
        sys.exit(1)
    normalize_file(sys.argv[1], sys.argv[2])
