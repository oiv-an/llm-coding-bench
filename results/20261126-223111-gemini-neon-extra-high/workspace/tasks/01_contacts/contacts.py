from __future__ import annotations

import csv
import os
import sys


def normalize_name(s: str) -> str:
    if not s:
        return ""
    words = s.split()
    normalized_words = [
        "-".join(part.capitalize() for part in word.split("-"))
        for word in words
    ]
    return " ".join(normalized_words)


def normalize_phone(s: str) -> str:
    if not s:
        return ""
    digits = "".join(ch for ch in s if "0" <= ch <= "9")
    if len(digits) == 11 and digits[0] in ("7", "8"):
        return "+7" + digits[1:]
    if len(digits) == 10 and digits[0] == "9":
        return "+7" + digits
    return ""


def normalize_email(s: str) -> str:
    if not s:
        return ""
    cleaned = s.strip().lower()
    if not cleaned or any(ch.isspace() for ch in cleaned):
        return ""
    parts = cleaned.split("@")
    if len(parts) != 2:
        return ""
    local, domain = parts
    if not local or "." not in domain:
        return ""
    if domain.startswith(".") or domain.endswith(".") or ".." in domain:
        return ""
    return cleaned


class _DSU:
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
            if ra < rb:
                self.parent[rb] = ra
            else:
                self.parent[ra] = rb


def normalize_file(src: str, dst: str) -> None:
    records: list[tuple[str, str, str]] = []
    with open(src, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = normalize_name(row.get("name") or "")
            phone = normalize_phone(row.get("phone") or "")
            email = normalize_email(row.get("email") or "")
            if not phone and not email:
                continue
            records.append((name, phone, email))

    dsu = _DSU(len(records))
    phone_owner: dict[str, int] = {}
    email_owner: dict[str, int] = {}

    for idx, (_, phone, email) in enumerate(records):
        if phone:
            if phone in phone_owner:
                dsu.union(idx, phone_owner[phone])
            else:
                phone_owner[phone] = idx
        if email:
            if email in email_owner:
                dsu.union(idx, email_owner[email])
            else:
                email_owner[email] = idx

    groups: dict[int, list[int]] = {}
    for idx in range(len(records)):
        root = dsu.find(idx)
        groups.setdefault(root, []).append(idx)

    merged: list[tuple[str, str, str]] = []
    for indices in groups.values():
        name = next((records[i][0] for i in indices if records[i][0]), "")
        phone = next((records[i][1] for i in indices if records[i][1]), "")
        email = next((records[i][2] for i in indices if records[i][2]), "")
        merged.append((name, phone, email))

    merged.sort()

    dst_dir = os.path.dirname(dst)
    if dst_dir:
        os.makedirs(dst_dir, exist_ok=True)

    with open(dst, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["name", "phone", "email"])
        writer.writerows(merged)


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("Usage: python3 contacts.py input.csv output.csv", file=sys.stderr)
        return 1
    normalize_file(argv[1], argv[2])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
