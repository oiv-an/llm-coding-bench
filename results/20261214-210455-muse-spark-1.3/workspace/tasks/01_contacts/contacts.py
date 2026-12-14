"""Task 01: contact normalization and deduplication.

Functions:
- normalize_name(s)   -> str
- normalize_phone(s)  -> str
- normalize_email(s)  -> str
- normalize_file(src, dst) -> None

CLI: python3 contacts.py input.csv output.csv
"""

import csv
import re
import sys

_MULTISPACE = re.compile(r"\s+")


def normalize_name(s: str) -> str:
    """Trim/collapse whitespace, capitalize each word and hyphen parts."""
    s = _MULTISPACE.sub(" ", s.strip())
    if not s:
        return ""
    words = []
    for word in s.split(" "):
        parts = word.split("-")
        parts = [p[:1].upper() + p[1:].lower() if p else p for p in parts]
        words.append("-".join(parts))
    return " ".join(words)


def normalize_phone(s: str) -> str:
    """Return '+7XXXXXXXXXX' or empty string."""
    digits = "".join(ch for ch in s if ch.isdigit())
    if len(digits) == 11 and digits[0] in ("7", "8"):
        return "+7" + digits[1:]
    if len(digits) == 10 and digits[0] == "9":
        return "+7" + digits
    return ""


def normalize_email(s: str) -> str:
    """Lowercase and validate local@domain.tld, else empty string."""
    s = s.strip().lower()
    if s.count("@") != 1:
        return ""
    local, domain = s.split("@")
    if not local or not domain:
        return ""
    if any(ch.isspace() for ch in s):
        return ""
    if "." not in domain:
        return ""
    if domain.startswith(".") or domain.endswith("."):
        return ""
    return s


def _merge_rows(rows):
    """rows: list of [name, phone, email] (already normalized, not dropped).

    Union-find over shared non-empty phone/email, transitive. Field of the
    merged contact is taken from the first row in file order having it non-empty.
    """
    parent = list(range(len(rows)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    by_phone = {}
    by_email = {}
    for i, (_, phone, email) in enumerate(rows):
        if phone:
            if phone in by_phone:
                union(by_phone[phone], i)
            else:
                by_phone[phone] = i
        if email:
            if email in by_email:
                union(by_email[email], i)
            else:
                by_email[email] = i

    groups = {}
    for i in range(len(rows)):
        groups.setdefault(find(i), []).append(i)

    merged = []
    for idxs in groups.values():
        name = phone = email = ""
        for i in idxs:  # idxs in increasing order since built by scanning
            if not name:
                name = rows[i][0]
            if not phone:
                phone = rows[i][1]
            if not email:
                email = rows[i][2]
        merged.append([name, phone, email])
    return merged


def normalize_file(src: str, dst: str) -> None:
    with open(src, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        raw = []
        for row in reader:
            if len(row) < 3:
                row = (list(row) + ["", "", ""])[:3]
            raw.append(row)

    rows = []
    for name, phone, email in raw:
        name = normalize_name(name or "")
        phone = normalize_phone(phone or "")
        email = normalize_email(email or "")
        if not phone and not email:
            continue
        rows.append([name, phone, email])

    merged = _merge_rows(rows)
    merged.sort(key=lambda r: (r[0], r[1], r[2]))

    with open(dst, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["name", "phone", "email"])
        writer.writerows(merged)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: python3 contacts.py input.csv output.csv", file=sys.stderr)
        sys.exit(2)
    normalize_file(sys.argv[1], sys.argv[2])
