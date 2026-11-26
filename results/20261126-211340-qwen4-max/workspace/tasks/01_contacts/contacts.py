"""Task 01: normalize and deduplicate contacts from CSV (stdlib only)."""

import csv
import re
import sys


def normalize_name(s: str) -> str:
    s = " ".join(s.split())
    words = []
    for word in s.split(" "):
        parts = [p[:1].upper() + p[1:].lower() for p in word.split("-")]
        words.append("-".join(parts))
    return " ".join(words)


def normalize_phone(s: str) -> str:
    digits = re.sub(r"\D", "", s)
    if len(digits) == 11 and digits[0] in "78":
        return "+7" + digits[1:]
    if len(digits) == 10 and digits[0] == "9":
        return "+7" + digits
    return ""


def normalize_email(s: str) -> str:
    s = s.strip().lower()
    if s.count("@") != 1:
        return ""
    if re.search(r"\s", s):
        return ""
    local, domain = s.split("@")
    if not local:
        return ""
    if "." not in domain:
        return ""
    if domain.startswith(".") or domain.endswith("."):
        return ""
    return s


def _normalize_row(row):
    return (
        normalize_name(row.get("name") or ""),
        normalize_phone(row.get("phone") or ""),
        normalize_email(row.get("email") or ""),
    )


def normalize_file(src: str, dst: str) -> None:
    with open(src, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = [_normalize_row(r) for r in reader]

    # Drop rows where both phone and email are empty after normalization.
    records = [(i, r) for i, r in enumerate(rows) if r[1] or r[2]]

    # Union-find over kept records; union by equal non-empty phone or email.
    parent = list(range(len(records)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    by_phone = {}
    by_email = {}
    for idx, (_, (name, phone, email)) in enumerate(records):
        if phone:
            if phone in by_phone:
                union(idx, by_phone[phone])
            else:
                by_phone[phone] = idx
        if email:
            if email in by_email:
                union(idx, by_email[email])
            else:
                by_email[email] = idx

    groups = {}
    for idx, (_, rec) in enumerate(records):
        groups.setdefault(find(idx), []).append(rec)

    result = []
    for members in groups.values():
        # members are in original file order; take first non-empty per field.
        name = next((m[0] for m in members if m[0]), "")
        phone = next((m[1] for m in members if m[1]), "")
        email = next((m[2] for m in members if m[2]), "")
        result.append((name, phone, email))

    result.sort(key=lambda r: (r[0], r[1], r[2]))

    with open(dst, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["name", "phone", "email"])
        writer.writerows(result)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: python3 contacts.py input.csv output.csv", file=sys.stderr)
        sys.exit(1)
    normalize_file(sys.argv[1], sys.argv[2])
