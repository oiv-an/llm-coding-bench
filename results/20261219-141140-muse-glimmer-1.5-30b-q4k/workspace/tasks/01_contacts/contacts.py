import csv
import re
import sys


def normalize_name(s: str) -> str:
    if s is None:
        return ""
    # Collapse whitespace and strip
    parts = s.split()
    if not parts:
        return ""
    out_words = []
    for word in parts:
        hyphen_parts = word.split("-")
        fixed = []
        for part in hyphen_parts:
            if part == "":
                fixed.append(part)
            else:
                fixed.append(part[:1].upper() + part[1:].lower())
        out_words.append("-".join(fixed))
    return " ".join(out_words)


def normalize_phone(s: str) -> str:
    if s is None:
        return ""
    digits = re.sub(r"\D", "", s)
    if len(digits) == 11 and digits[0] in ("7", "8"):
        return "+7" + digits[1:]
    if len(digits) == 10 and digits[0] == "9":
        return "+7" + digits
    return ""


def normalize_email(s: str) -> str:
    if s is None:
        return ""
    t = s.strip().lower()
    if not t:
        return ""
    if any(ch.isspace() for ch in t):
        return ""
    if t.count("@") != 1:
        return ""
    local, domain = t.split("@")
    if not local:
        return ""
    if not domain or "." not in domain:
        return ""
    if domain.startswith(".") or domain.endswith("."):
        return ""
    return t


def normalize_file(src: str, dst: str) -> None:
    with open(src, "r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        rows = list(reader)
    if not rows:
        records = []
    else:
        # First row is header
        data_rows = rows[1:]
        records = []
        for row in data_rows:
            if not row:
                continue
            # Pad / truncate to 3
            if len(row) < 3:
                row = row + [""] * (3 - len(row))
            elif len(row) > 3:
                row = row[:3]
            name = normalize_name(row[0])
            phone = normalize_phone(row[1])
            email = normalize_email(row[2])
            if phone == "" and email == "":
                continue
            records.append((name, phone, email))

    n = len(records)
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

    phone_to_idx = {}
    email_to_idx = {}
    for idx, (_, phone, email) in enumerate(records):
        if phone:
            if phone in phone_to_idx:
                union(idx, phone_to_idx[phone])
            else:
                phone_to_idx[phone] = idx
        if email:
            if email in email_to_idx:
                union(idx, email_to_idx[email])
            else:
                email_to_idx[email] = idx

    groups = {}
    for idx in range(n):
        groups.setdefault(find(idx), []).append(idx)

    merged = []
    for idxs in groups.values():
        # idxs are in input order because iterated increasing
        name = ""
        phone = ""
        email = ""
        for i in idxs:
            nm, ph, em = records[i]
            if not name and nm:
                name = nm
            if not phone and ph:
                phone = ph
            if not email and em:
                email = em
        merged.append((name, phone, email))

    merged.sort(key=lambda r: (r[0], r[1], r[2]))

    with open(dst, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["name", "phone", "email"])
        for r in merged:
            writer.writerow(r)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(f"Usage: {sys.argv[0]} input.csv output.csv", file=sys.stderr)
        sys.exit(1)
    normalize_file(sys.argv[1], sys.argv[2])
