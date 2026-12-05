#!/usr/bin/env python3
"""Task 01: normalize and deduplicate contacts from a CSV file."""
import csv
import re
import sys


def normalize_name(s: str) -> str:
    # Collapse whitespace, then capitalize each word; hyphenated parts too.
    words = s.split()
    out_words = []
    for w in words:
        out_words.append("-".join(p[:1].upper() + p[1:].lower() for p in w.split("-") if p != ""))
        # Preserve odd input like "a--b" gracefully: only non-empty parts.
    return " ".join(out_words)


def normalize_phone(s: str) -> str:
    digits = re.sub(r"\D", "", s)
    if len(digits) == 11 and digits[0] in ("7", "8"):
        return "+7" + digits[-10:]
    if len(digits) == 10 and digits[0] == "9":
        return "+7" + digits
    return ""


def normalize_email(s: str) -> str:
    e = s.strip().lower()
    if not e or " " in e:
        return ""
    if e.count("@") != 1:
        return ""
    local, domain = e.split("@", 1)
    if not local or "." not in domain:
        return ""
    if domain.startswith(".") or domain.endswith("."):
        return ""
    return e


def _normalize_row(name: str, phone: str, email: str):
    return (normalize_name(name), normalize_phone(phone), normalize_email(email))


def normalize_file(src: str, dst: str) -> None:
    rows = []  # list of [name, phone, email], normalized
    with open(src, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            name, phone, email = _normalize_row(
                r.get("name") or "", r.get("phone") or "", r.get("email") or ""
            )
            if not phone and not email:
                continue  # drop rows with no contact data
            rows.append([name, phone, email])

    n = len(rows)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    # Union by phone and email (non-empty values only).
    for key in (1, 2):
        seen = {}
        for i, row in enumerate(rows):
            v = row[key]
            if not v:
                continue
            if v in seen:
                union(seen[v], i)
            else:
                seen[v] = i

    groups = {}
    order = []
    for i, row in enumerate(rows):
        root = find(i)
        if root not in groups:
            groups[root] = ["", "", ""]
            order.append(root)
        g = groups[root]
        for k in range(3):
            if not g[k] and row[k]:
                g[k] = row[k]

    merged = sorted((tuple(groups[r]) for r in order))

    with open(dst, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["name", "phone", "email"])
        writer.writerows(merged)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: python3 contacts.py input.csv output.csv", file=sys.stderr)
        sys.exit(1)
    normalize_file(sys.argv[1], sys.argv[2])